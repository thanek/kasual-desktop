"""The interface size the user picks, and the share of the screen a tile fills at it."""

from fractions import Fraction

import pytest

from domain.appearance.interface_size import COMPACT, LARGE, STANDARD, InterfaceSizeSelection
from infrastructure.common.catalog import preferences


@pytest.fixture
def stored(monkeypatch):
    data = {}
    monkeypatch.setattr(preferences, "_read", lambda: dict(data))
    monkeypatch.setattr(preferences, "_write", data.update)
    return data


@pytest.mark.parametrize("size, share", [
    (LARGE, Fraction(1, 3)), (STANDARD, Fraction(1, 4)), (COMPACT, Fraction(1, 5))])
def test_a_tile_fills_the_share_of_the_chosen_size(stored, size, share):
    stored["interface_size"] = size
    assert InterfaceSizeSelection(preferences.DesktopInterfaceSizePreference()).worn_tile_share == share


def test_the_preference_starts_standard_survives_and_ignores_nonsense(stored):
    preference = preferences.DesktopInterfaceSizePreference()
    assert preference.chosen() == STANDARD
    preference.set_chosen(COMPACT)
    assert preference.chosen() == COMPACT
    stored["interface_size"] = "gigantic"
    assert preference.chosen() == STANDARD


def test_a_size_picked_now_is_worn_only_after_a_restart(stored):
    selection = InterfaceSizeSelection(preferences.DesktopInterfaceSizePreference())
    selection.choose(LARGE)
    assert selection.awaits_restart()
    assert selection.worn_tile_share == Fraction(1, 4)
