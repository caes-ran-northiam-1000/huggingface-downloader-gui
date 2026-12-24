"""
Helper functions and constants for Rama Hugging Face Downloader.
"""

import fnmatch
import os
import re
import shutil
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Generator, Optional

try:
    from huggingface_hub.utils import filter_repo_objects
except ImportError:
    def filter_repo_objects(items, *, allow_patterns: Optional[list] = None, **_kwargs) -> Generator:
        pats = allow_patterns or []
        for item in items:
            if not pats or any(fnmatch.fnmatch(item, p) for p in pats):
                yield item


APP_NAME = "Rama Hugging Face Downloader"
ORG_NAME = "HFTools"
REPO_RE = re.compile(r"^[A-Za-z0-9_.\-]+(/[A-Za-z0-9_.\-]+)?$")
TOKEN_URL = "https://huggingface.co/settings/tokens"
USER_AGENT = "hf-model-downloader/2.0"
DEFAULT_CHUNK_SIZE = 1024 * 1024
DEFAULT_PARALLEL_FILES = 4
MAX_RETRIES = 3
RETRY_DELAY = 5


class DownloadCancelled(Exception):
    """Raised inside download threads when the user presses Cancel."""


class UserFacingError(Exception):
    """An error whose message is safe and useful to show directly."""


def human_size(num_bytes: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(num_bytes) < 1024 or unit == "TB":
            return f"{num_bytes:.1f} {unit}" if unit != "B" else f"{int(num_bytes)} B"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def human_time(seconds: float) -> str:
    seconds = int(max(0, seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def valid_repo(repo: str) -> bool:
    """Valid 'owner/name' or 'name', and no segment made only of dots."""
    if not REPO_RE.match(repo):
        return False
    return all(segment.strip(".") for segment in repo.split("/"))


def resolve_token(entered: str) -> str:
    """Field value, then env vars, then a token saved by `huggingface-cli login`."""
    entered = entered.strip()
    if entered:
        return entered
    env = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if env:
        return env.strip()
    try:
        from huggingface_hub import get_token
        return (get_token() or "").strip()
    except Exception:
        return ""


def nearest_existing_dir(path: Path) -> Path:
    path = path.expanduser()
    while not path.exists() and path != path.parent:
        path = path.parent
    return path


class _StripAuthOnCrossHostRedirect(urllib.request.HTTPRedirectHandler):
    """Hub files redirect to a CDN; the bearer token must not follow them there."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is not None:
            old_host = urllib.parse.urlparse(req.full_url).netloc
            new_host = urllib.parse.urlparse(newurl).netloc
            if old_host != new_host:
                new_req.remove_header("Authorization")
        return new_req
