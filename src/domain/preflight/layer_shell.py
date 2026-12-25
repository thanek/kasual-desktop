"""LayerShellQt, without which nothing but GNOME's extension can place Kasual Desktop's windows."""

from collections.abc import Callable

from domain.setup.plan import Assessment, Check, StatusLine, Subject
from domain.setup.ports import Requirement
from domain.shared.i18n import translate


class LayerShellSurfaces(Requirement):
    def __init__(self, available: Callable[[], bool]) -> None:
        self._available = available

    def subject(self) -> Subject:
        return Subject(
            title=translate(
                "Kasual Desktop", "Kasual Desktop cannot place its own windows"),
            unsupported="",
        )

    def assess(self) -> Assessment:
        return Assessment((self._status(),))

    def satisfied(self, check: Check) -> bool:
        return False

    def _status(self) -> StatusLine:
        if self._available():
            return StatusLine(
                translate(
                    "Kasual Desktop",
                    "The compositor sizes Kasual Desktop's surfaces"),
                met=True,
            )
        return StatusLine(
            translate(
                "Kasual Desktop", "LayerShellQt for Qt 6 is missing or too old"),
            met=False,
            detail=translate(
                "Kasual Desktop",
                "Wayland lets no application position its own windows, so Kasual "
                "Desktop asks the compositor to anchor them through wlr-layer-shell. "
                "Without it the Desktop, the Home header and the hint bar land "
                "wherever the compositor happens to put them.",
            ),
        )
