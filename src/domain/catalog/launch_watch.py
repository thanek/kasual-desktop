"""When a game launched from a library has ended, so its tile can leave the favorites row."""


class LaunchWatch:
    def __init__(self, patience_ms: int) -> None:
        self._patience_ms = patience_ms
        self._started_ms: dict[str, float] = {}
        self._seen_running: set[str] = set()

    def started(self, app_id: str, now_ms: float) -> None:
        self._started_ms[app_id] = now_ms
        self._seen_running.discard(app_id)

    def forget(self, app_id: str) -> None:
        self._started_ms.pop(app_id, None)
        self._seen_running.discard(app_id)

    def has_ended(self, app_id: str, running: bool, now_ms: float) -> bool:
        if running:
            self._seen_running.add(app_id)
            return False
        never_came = now_ms - self._started_ms.get(app_id, now_ms) >= self._patience_ms
        return app_id in self._seen_running or never_came
