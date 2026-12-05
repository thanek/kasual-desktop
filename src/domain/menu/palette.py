"""The predefined colour palette offered for tiles and the accent, and how a colour is named against it."""

from collections.abc import Sequence

from domain.shared.i18n import translate

TILE_COLORS: tuple[str, ...] = (
    "#0B1220", # Midnight Blue
    "#112240", # Deep Navy
    "#1E293B", # Dark Slate
    "#155E75", # Ocean Blue
    "#0369A1", # Cyan Blue
    "#1D4ED8", # Accent Blue
    "#4338CA", # Accent Indigo
    "#6D28D9", # Accent Violet
    "#9D174D", # Accent Crimson
    "#166534", # Accent Green
    "#0EA5E9", # Neon Sky Blue
    "#2563EB", # Electric Blue
    "#4F46E5", # Vivid Indigo
    "#7C3AED", # Neon Purple
    "#A21CAF", # Deep Magenta
    "#DB2777", # Hot Pink
    "#DC2626", # Arcade Red
    "#EA580C", # Burnt Orange
    "#CA8A04", # Retro Gold
    "#16A34A"  # Neon Green
)


def palette_label(color: str | None, palette: Sequence[str] = TILE_COLORS) -> str:
    if color is not None and color.lower() in (offered.lower() for offered in palette):
        return translate("Kasual Desktop", "From the palette")
    return translate("Kasual Desktop", "Custom")
