"""How large Kasual Desktop draws itself, told by how much of the screen's height a tile fills, worn from the next start."""

from fractions import Fraction

from domain.appearance.look_choices import LookPreference
from domain.appearance.worn_after_restart import WornAfterRestart
from domain.shared.i18n import translate

LARGE = "large"
STANDARD = "standard"
COMPACT = "compact"
INTERFACE_SIZES = (LARGE, STANDARD, COMPACT)
DEFAULT_INTERFACE_SIZE = STANDARD

_TILE_SHARE_OF_SCREEN_HEIGHT = {
    LARGE: Fraction(1, 3),
    STANDARD: Fraction(1, 4),
    COMPACT: Fraction(1, 5),
}

InterfaceSizePreference = LookPreference[str]


def interface_size_label(size: str) -> str:
    return {
        LARGE: translate("Kasual Desktop", "Large"),
        STANDARD: translate("Kasual Desktop", "Standard"),
        COMPACT: translate("Kasual Desktop", "Compact"),
    }[size]


class InterfaceSizeSelection(WornAfterRestart[str]):
    def __init__(self, preference: InterfaceSizePreference) -> None:
        super().__init__(preference, INTERFACE_SIZES, interface_size_label)

    @property
    def worn_tile_share(self) -> Fraction:
        return _TILE_SHARE_OF_SCREEN_HEIGHT[self.worn]
