"""What a tile says about its app, and when a launched app stops counting as still starting."""

from enum import Enum


class AppStatus(Enum):
    IDLE = "idle"
    STARTING = "starting"
    RUNNING = "running"
    CLOSING = "closing"


class StartingApps:
    def __init__(self, patience_ms: int) -> None:
        self._patience_ms = patience_ms
        self._started_ms: dict[str, float] = {}

    def started(self, app_id: str, now_ms: float) -> None:
        self._started_ms[app_id] = now_ms

    def forget(self, app_id: str) -> None:
        self._started_ms.pop(app_id, None)

    def rename(self, app_id: str, new_id: str) -> None:
        if app_id in self._started_ms:
            self._started_ms[new_id] = self._started_ms.pop(app_id)

    def awaits(self, app_id: str) -> bool:
        return app_id in self._started_ms

    def still_starting(self, app_id: str, has_window: bool, may_still_come: bool, now_ms: float) -> bool:
        if not self.awaits(app_id):
            return False
        out_of_patience = now_ms - self._started_ms[app_id] >= self._patience_ms
        if has_window or not may_still_come or out_of_patience:
            self.forget(app_id)
            return False
        return True
