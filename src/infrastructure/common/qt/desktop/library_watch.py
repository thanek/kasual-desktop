"""Looks for newly installed and removed games while the Desktop is in front."""

from collections.abc import Callable, Sequence

from PyQt6.QtCore import QObject, QTimer

from domain.provisioning.game_library import GameShelf
from infrastructure.common.qt.background_lookup import BackgroundLookup

_RESCAN_MS = 15_000


class LibraryWatch(QObject):
    def __init__(self, scan: Callable[[], Sequence[GameShelf]], on_scanned: Callable[[Sequence[GameShelf]], None],
                 interval_ms: int = _RESCAN_MS, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._scan = scan
        self._on_scanned = on_scanned
        self._lookup = BackgroundLookup()
        self._rounds = QTimer(self)
        self._rounds.setInterval(interval_ms)
        self._rounds.timeout.connect(self._rescan)

    def play(self) -> None:
        if not self._rounds.isActive():
            self._rounds.start()

    def pause(self) -> None:
        self._rounds.stop()
        self.drop_scan_under_way()

    def drop_scan_under_way(self) -> None:
        self._lookup.abandon()

    def _rescan(self) -> None:
        if not self._lookup.is_running:
            self._lookup.start(self._scan, then=self._hand_over)

    def _hand_over(self, shelves: Sequence[GameShelf] | None) -> None:
        if shelves is not None:
            self._on_scanned(shelves)
