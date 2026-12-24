"""
Download worker for Rama Hugging Face Downloader.
"""

import os
import shutil
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from huggingface_hub import HfApi, hf_hub_url
from huggingface_hub.utils import GatedRepoError, RepositoryNotFoundError

from helpers import (
    DownloadCancelled,
    UserFacingError,
    human_size,
    nearest_existing_dir,
    filter_repo_objects,
    _StripAuthOnCrossHostRedirect,
    DEFAULT_CHUNK_SIZE,
    DEFAULT_PARALLEL_FILES,
    MAX_RETRIES,
    RETRY_DELAY,
    USER_AGENT,
)


class DownloadWorker(QThread):
    status = Signal(str)
    log = Signal(str)
    progress = Signal(object, object, float, float)
    succeeded = Signal(str, object, float)
    failed = Signal(str)
    cancelled = Signal()
    paused = Signal()
    resumed = Signal()

    def __init__(self, repo_id, revision, base_dir, local_dir, token, patterns, chunk_size=None, parallel_files=None, max_retries=None, retry_delay=None):
        super().__init__()
        self.repo_id = repo_id
        self.revision = revision
        self.base_dir = Path(base_dir)
        self.local_dir = Path(local_dir)
        self.token = token
        self.patterns = patterns
        self.chunk_size = chunk_size or DEFAULT_CHUNK_SIZE
        self.parallel_files = parallel_files or DEFAULT_PARALLEL_FILES
        self.max_retries = max_retries if max_retries is not None else MAX_RETRIES
        self.retry_delay = retry_delay if retry_delay is not None else RETRY_DELAY

        self._cancelled = False
        self._paused = False
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._done = 0
        self._opener = urllib.request.build_opener(_StripAuthOnCrossHostRedirect)

    def request_cancel(self):
        self._cancelled = True
        self._stop.set()

    def request_pause(self):
        self._paused = True
        self._pause_event.clear()
        self.paused.emit()

    def request_resume(self):
        self._paused = False
        self._pause_event.set()
        self.resumed.emit()

    def _add(self, n: int):
        with self._lock:
            self._done += n

    def _current_done(self) -> int:
        with self._lock:
            return self._done

    def _dest(self, rel: str) -> Path:
        root = self.local_dir.resolve()
        dest = (root / rel).resolve()
        if root != dest and root not in dest.parents:
            raise UserFacingError(f"Refusing unsafe file path in repository: {rel}")
        return dest

    @staticmethod
    def _part(dest: Path) -> Path:
        return dest.with_name(dest.name + ".part")

    def run(self):
        try:
            self._run()
        except DownloadCancelled:
            self.cancelled.emit()
        except GatedRepoError:
            self.failed.emit(
                "This repository is gated. Accept its license on the model page "
                "while logged in, then supply an access token."
            )
        except RepositoryNotFoundError:
            self.failed.emit(
                "Repository not found, or it is private. Check the name and "
                "provide an access token if it is private."
            )
        except UserFacingError as exc:
            self.failed.emit(str(exc))
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                self.failed.emit(
                    "Access denied. The model may be gated or private: accept its "
                    "license on the model page and supply a valid access token."
                )
            elif exc.code == 404:
                self.failed.emit("A file was not found on the Hub (HTTP 404).")
            else:
                self.failed.emit(f"HTTP error {exc.code}: {exc.reason}")
        except urllib.error.URLError as exc:
            self.failed.emit(f"Network error: {exc.reason}")
        except Exception as exc:
            if self._cancelled:
                self.cancelled.emit()
            else:
                self.failed.emit(f"{type(exc).__name__}: {exc}")

    def _run(self):
        self.status.emit("Fetching repository metadata...")
        api = HfApi(token=self.token or None)
        info = api.model_info(self.repo_id, revision=self.revision, files_metadata=True)
        by_name = {s.rfilename: s for s in (info.siblings or [])}
        names = list(filter_repo_objects(by_name.keys(), allow_patterns=self.patterns or None))
        selected = [by_name[n] for n in names]

        if not selected:
            if self.patterns:
                raise UserFacingError(
                    "No files in the repository match your file filter: "
                    + ", ".join(self.patterns)
                )
            raise UserFacingError("The repository contains no files.")

        pinned_revision = info.sha or self.revision

        plans = []
        total = 0
        already = 0
        skipped = 0
        for sibling in selected:
            rel = sibling.rfilename
            size = int(sibling.size or 0)
            dest = self._dest(rel)
            part = self._part(dest)
            total += size
            if size and dest.is_file() and dest.stat().st_size == size:
                already += size
                skipped += 1
                continue
            if size and part.is_file():
                already += min(part.stat().st_size, size)
            url = hf_hub_url(self.repo_id, rel, revision=pinned_revision)
            plans.append((rel, size, url, dest))

        remaining = total - already
        self.log.emit(
            f"Repo: {self.repo_id} @ {self.revision} | "
            f"{len(selected)} file(s), {human_size(total)}"
        )
        if skipped:
            self.log.emit(f"{skipped} file(s) already complete; resuming the rest.")
        self.log.emit(f"Destination: {self.local_dir}")

        if remaining > 0:
            free = shutil.disk_usage(nearest_existing_dir(self.base_dir)).free
            if free < remaining:
                raise UserFacingError(
                    f"Not enough disk space: {human_size(remaining)} needed, "
                    f"{human_size(free)} free."
                )

        self.local_dir.mkdir(parents=True, exist_ok=True)
        with self._lock:
            self._done = already
        self.status.emit("Downloading...")

        started = time.monotonic()
        window = deque([(started, already)])
        first_error = None

        pool = ThreadPoolExecutor(max_workers=self.parallel_files)
        try:
            pending = {pool.submit(self._download_one, p) for p in plans}
            while pending:
                finished, pending = wait(pending, timeout=0.2, return_when=FIRST_COMPLETED)
                now = time.monotonic()
                done = self._current_done()
                window.append((now, done))
                while len(window) > 2 and now - window[0][0] > 3.0:
                    window.popleft()
                span = window[-1][0] - window[0][0]
                speed = (window[-1][1] - window[0][1]) / span if span > 0 else 0.0
                eta = (total - done) / speed if speed > 0 else 0.0
                self.progress.emit(done, total, max(speed, 0.0), eta)
                if self._paused:
                    self.status.emit("Paused")
                    while self._paused and not self._cancelled:
                        time.sleep(0.1)
                    if not self._cancelled:
                        self.status.emit("Downloading...")

                for fut in finished:
                    exc = fut.exception()
                    if exc is not None and first_error is None:
                        first_error = exc
                        self._stop.set()
        finally:
            pool.shutdown(wait=True, cancel_futures=True)

        if self._cancelled:
            raise DownloadCancelled()
        if first_error is not None:
            raise first_error

        done = self._current_done()
        self.progress.emit(done, total, 0.0, 0.0)
        self.succeeded.emit(str(self.local_dir), done - already, time.monotonic() - started)

    def _download_one(self, plan):
        rel, size, url, dest = plan
        if self._stop.is_set():
            raise DownloadCancelled()
        self._pause_event.wait()
        if self._stop.is_set():
            raise DownloadCancelled()

        dest.parent.mkdir(parents=True, exist_ok=True)
        part = self._part(dest)

        offset = part.stat().st_size if part.is_file() else 0
        if size and offset > size:
            part.unlink()
            self._add(-offset)
            offset = 0

        headers = {"User-Agent": USER_AGENT}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if offset:
            headers["Range"] = f"bytes={offset}-"

        last_error = None
        for attempt in range(self.max_retries + 1):
            if self._stop.is_set():
                raise DownloadCancelled()

            try:
                resp = self._opener.open(urllib.request.Request(url, headers=headers), timeout=30)
            except urllib.error.HTTPError as exc:
                if exc.code == 416 and size and offset == size:
                    os.replace(part, dest)
                    self.log.emit(f"[ok] {rel}")
                    return
                if attempt < self.max_retries:
                    last_error = exc
                    self.log.emit(f"[retry {attempt + 1}/{self.max_retries}] {rel}")
                    time.sleep(self.retry_delay)
                    continue
                raise
            except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
                if attempt < self.max_retries:
                    last_error = exc
                    self.log.emit(f"[retry {attempt + 1}/{self.max_retries}] {rel}")
                    time.sleep(self.retry_delay)
                    continue
                raise

            with resp:
                if offset and getattr(resp, "status", 200) != 206:
                    self._add(-offset)
                    offset = 0
                with open(part, "ab" if offset else "wb") as fh:
                    while True:
                        if self._stop.is_set():
                            raise DownloadCancelled()
                        self._pause_event.wait()
                        if self._stop.is_set():
                            raise DownloadCancelled()
                        chunk = resp.read(self.chunk_size)
                        if not chunk:
                            break
                        fh.write(chunk)
                        self._add(len(chunk))

            if size and part.stat().st_size != size:
                if attempt < self.max_retries:
                    last_error = UserFacingError(
                        f"Incomplete download for {rel} "
                        f"({part.stat().st_size} of {size} bytes)"
                    )
                    self.log.emit(f"[retry {attempt + 1}/{self.max_retries}] {rel}")
                    time.sleep(self.retry_delay)
                    continue
                raise UserFacingError(
                    f"Incomplete download for {rel} "
                    f"({part.stat().st_size} of {size} bytes). Re-run to resume."
                )
            os.replace(part, dest)
            self.log.emit(f"[ok] {rel}")
            return

        if last_error:
            raise last_error
