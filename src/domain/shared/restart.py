"""The port that restarts Kasual Desktop."""

from typing import Protocol


class SessionRestart(Protocol):
    def restart(self) -> None: ...
