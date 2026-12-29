"""A setting that is either on or off, and one offered before it takes effect."""

from typing import Protocol


class Switch(Protocol):
    def is_enabled(self) -> bool: ...
    def set_enabled(self, enabled: bool) -> None: ...


class OfferedSwitch:
    def __init__(self, label: str, switch: Switch) -> None:
        self.label = label
        self._switch = switch
        self._wanted = switch.is_enabled()

    @property
    def is_on(self) -> bool:
        return self._wanted

    def toggle(self) -> None:
        self._wanted = not self._wanted

    def apply(self) -> None:
        if self._wanted != self._switch.is_enabled():
            self._switch.set_enabled(self._wanted)
