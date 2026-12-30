"""A file of the user's own that a setting can point at."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import PurePath


@dataclass(frozen=True)
class OwnFile:
    path:   str | None
    exists: Callable[[str], bool]

    @property
    def is_there(self) -> bool:
        return self.path is not None and self.exists(self.path)

    @property
    def folder(self) -> str | None:
        return str(PurePath(self.path).parent) if self.path is not None else None

    def label(self, before_picking: str, once_picked: str) -> str:
        return before_picking if self.path is None else once_picked.format(PurePath(self.path).name)
