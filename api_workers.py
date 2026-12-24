"""
API worker threads for Rama Hugging Face Downloader.
"""

from typing import Optional

from PySide6.QtCore import QThread, Signal

from huggingface_hub import HfApi


class TokenCheckWorker(QThread):
    ok = Signal(str)
    error = Signal(str)

    def __init__(self, token: str):
        super().__init__()
        self.token = token

    def run(self) -> None:
        try:
            info = HfApi(token=self.token).whoami()
            self.ok.emit(str(info.get("name", "unknown")))
        except Exception as exc:
            self.error.emit(str(exc))


class ModelSearchWorker(QThread):
    results = Signal(list)
    error = Signal(str)

    def __init__(self, query: str, token: Optional[str] = None):
        super().__init__()
        self.query = query
        self.token = token

    def run(self) -> None:
        try:
            api = HfApi(token=self.token or None)
            models = api.list_models(
                search=self.query,
                limit=10,
                sort="downloads"
            )
            results = [{"id": m.modelId, "author": m.author or "", "downloads": m.downloads or 0} for m in models]
            self.results.emit(results)
        except Exception as exc:
            self.error.emit(str(exc))


class ModelInfoWorker(QThread):
    info = Signal(dict)
    error = Signal(str)

    def __init__(self, repo_id: str, token: Optional[str] = None):
        super().__init__()
        self.repo_id = repo_id
        self.token = token

    def run(self) -> None:
        try:
            api = HfApi(token=self.token or None)
            info = api.model_info(self.repo_id)
            model_data = {
                "id": info.modelId,
                "author": info.author or "",
                "downloads": info.downloads or 0,
                "likes": info.likes or 0,
                "tags": info.tags or [],
                "pipeline_tag": info.pipeline_tag or "",
                "siblings": len(info.siblings or []),
                "size": sum(s.size or 0 for s in (info.siblings or [])),
            }
            self.info.emit(model_data)
        except Exception as exc:
            self.error.emit(str(exc))
