"""The hint bar draws the controls the player reached for last: the pad in their hands, or the keyboard."""

from typing import Protocol

from kasual_kit.glyph_set import KEYBOARD, GlyphSet
from kasual_kit.pad_controls import PadFamily


class GlyphsView(Protocol):
    def show_glyphs_for(self, glyphs: GlyphSet) -> None: ...


class ControlsInHand:
    def __init__(self, view: GlyphsView, *, pad_connected: bool) -> None:
        self._view = view
        self._pad_family = PadFamily.XBOX
        self._shown: GlyphSet | None = None
        self._show(self._pad_family if pad_connected else KEYBOARD)

    def pad_connected(self, family: PadFamily) -> None:
        self._pad_family = family
        self._show(family)

    def pad_disconnected(self) -> None:
        self._show(KEYBOARD)

    def pad_used(self) -> None:
        self._show(self._pad_family)

    def keys_used(self) -> None:
        self._show(KEYBOARD)

    def _show(self, glyphs: GlyphSet) -> None:
        if glyphs != self._shown:
            self._shown = glyphs
            self._view.show_glyphs_for(glyphs)
