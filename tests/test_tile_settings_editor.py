"""Tests for editing a tile's settings in the live catalog and on disk alike."""

import pytest

from domain.catalog.app import App
from domain.catalog.catalog import AppCatalog
from domain.catalog.live_catalog import LiveCatalog
from domain.catalog.tile_settings_editor import TileSettingsEditor
from domain.input.vocabulary import GlobalTrigger, Trigger


class FakeStore:
    def __init__(self):
        self.saved = []

    def save(self, index, changes):
        self.saved.append((index, changes))


@pytest.fixture
def catalog():
    return LiveCatalog(AppCatalog((
        App(name="A", command="a"),
        App(name="B", command="b", color="#111111", recall_menu_trigger=Trigger.HOME_HOLD,
            minimizes_on_launch=True, env={"X": "1"}))))


@pytest.fixture
def store():
    return FakeStore()


@pytest.fixture
def editor(catalog, store):
    return TileSettingsEditor(catalog, store, library_shortcuts=None)


def test_a_changed_setting_reaches_the_catalog_and_only_its_key_the_disk(editor, catalog, store):
    editor.set_color(1, "#ff0000")
    assert (catalog[0].color, catalog[1].color) == (App.color, "#ff0000")
    assert store.saved == [(1, {"X-Kasual-Color": "#ff0000"})]


def test_going_back_to_the_default_drops_the_key(editor, catalog, store):
    editor.set_recall_trigger(1, GlobalTrigger.NOT_CHOSEN)
    editor.set_minimize_on_launch(1, False)
    assert catalog[1].recall_menu_trigger is GlobalTrigger.NOT_CHOSEN
    assert catalog[1].minimizes_on_launch is False
    assert store.saved == [(1, {"X-Kasual-RecallMenuTrigger": None}),
                           (1, {"X-Kasual-MinimizeOnLaunch": None})]


def test_settings_other_than_the_default_are_written(editor, store):
    editor.set_recall_trigger(0, Trigger.HOME_HOLD)
    editor.set_minimize_on_launch(0, True)
    assert store.saved == [(0, {"X-Kasual-RecallMenuTrigger": Trigger.HOME_HOLD}),
                           (0, {"X-Kasual-MinimizeOnLaunch": "true"})]
