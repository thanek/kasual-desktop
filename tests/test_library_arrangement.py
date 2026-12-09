"""Tests for showing the game libraries on the home screen in the user's order."""

from domain.provisioning.game_library import GameShelf
from domain.provisioning.library_arrangement import ArrangedLibrary, LibraryArrangement


class FakePreference:
    def __init__(self, order=(), hidden=(), titles_shown=True):
        self.stored_order = list(order)
        self.stored_hidden = set(hidden)
        self.stored_titles_shown = titles_shown

    def order(self):
        return list(self.stored_order)

    def set_order(self, order):
        self.stored_order = list(order)

    def hidden(self):
        return set(self.stored_hidden)

    def set_hidden(self, hidden):
        self.stored_hidden = set(hidden)

    def titles_shown(self):
        return self.stored_titles_shown

    def set_titles_shown(self, shown):
        self.stored_titles_shown = shown


def build(order=(), hidden=(), supported=("Steam", "Heroic")):
    preference = FakePreference(order, hidden)
    return LibraryArrangement(preference, list(supported)), preference


def _shelf(launcher):
    return GameShelf(launcher, [])


def test_shows_every_supported_library_in_their_own_order_at_first():
    arrangement, _preference = build()
    assert arrangement.libraries() == [ArrangedLibrary("Steam", True), ArrangedLibrary("Heroic", True)]


def test_a_newly_supported_library_joins_at_the_end():
    arrangement, _preference = build(order=["Heroic", "Steam"], supported=("Steam", "Heroic", "Lutris"))
    assert [library.launcher for library in arrangement.libraries()] == ["Heroic", "Steam", "Lutris"]


def test_a_library_no_longer_supported_is_forgotten():
    arrangement, _preference = build(order=["Lutris", "Heroic", "Steam"])
    assert [library.launcher for library in arrangement.libraries()] == ["Heroic", "Steam"]


def test_flipping_hides_and_shows_a_library():
    arrangement, preference = build()
    arrangement.flip("Heroic")
    assert preference.stored_hidden == {"Heroic"}
    arrangement.flip("Heroic")
    assert preference.stored_hidden == set()


def test_moving_swaps_with_the_neighbour():
    arrangement, preference = build()
    assert arrangement.move("Heroic", -1)
    assert preference.stored_order == ["Heroic", "Steam"]


def test_cannot_move_past_either_end():
    arrangement, preference = build()
    assert not arrangement.move("Steam", -1)
    assert not arrangement.move("Heroic", +1)
    assert preference.stored_order == []


def test_shown_shelves_follow_the_order_and_leave_the_hidden_out():
    arrangement, _preference = build(order=["Heroic", "Steam"], hidden=["Steam"])
    shown = arrangement.shown([_shelf("Steam"), _shelf("Heroic")])
    assert [shelf.launcher for shelf in shown] == ["Heroic"]


def test_ordered_shelves_keep_the_hidden_ones():
    arrangement, _preference = build(order=["Heroic", "Steam"], hidden=["Steam"])
    ordered = arrangement.ordered([_shelf("Steam"), _shelf("Heroic")])
    assert [shelf.launcher for shelf in ordered] == ["Heroic", "Steam"]


def test_flipping_titles_hides_and_shows_the_shelf_labels():
    arrangement, preference = build()
    assert arrangement.titles_shown()
    arrangement.flip_titles()
    assert not preference.stored_titles_shown
    arrangement.flip_titles()
    assert arrangement.titles_shown()
