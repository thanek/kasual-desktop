"""Tests for AppCatalog — the domain placement rule for the app catalog.

The freedesktop→App mapping is tested in test_domain_app.py; the file I/O in
test_app_config.py. Here we pin the ordering rule (X-Kasual-Order ascending,
ties broken by source) and the Sequence behaviour consumers rely on.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from collections.abc import Sequence

from domain.catalog.app import App
from domain.catalog.catalog import AppCatalog
from domain.input.vocabulary import GlobalTrigger, Trigger


def _app(name: str) -> App:
    return App(name=name, command=name.lower())


class TestFromEntries:
    def test_orders_by_ascending_order_key(self):
        cat = AppCatalog.from_entries([
            (20, "b.desktop", _app("B")),
            (10, "a.desktop", _app("A")),
        ])
        assert [a.name for a in cat] == ["A", "B"]

    def test_ties_broken_by_source(self):
        cat = AppCatalog.from_entries([
            (10, "z.desktop", _app("Z")),
            (10, "a.desktop", _app("A")),
            (10, "m.desktop", _app("M")),
        ])
        assert [a.name for a in cat] == ["A", "M", "Z"]

    def test_explicit_order_before_default(self):
        # ORDER_DEFAULT (large) entries fall after explicitly-ordered ones.
        cat = AppCatalog.from_entries([
            (10_000, "z.desktop", _app("Z")),
            (10,     "a.desktop", _app("A")),
            (10_000, "m.desktop", _app("M")),
        ])
        assert [a.name for a in cat] == ["A", "M", "Z"]

    def test_empty(self):
        assert list(AppCatalog.from_entries([])) == []


class TestSwapped:
    def test_exchanges_two_positions(self):
        cat = AppCatalog((_app("A"), _app("B"), _app("C")))
        out = cat.swapped(0, 2)
        assert [a.name for a in out] == ["C", "B", "A"]

    def test_adjacent_swap(self):
        cat = AppCatalog((_app("A"), _app("B"), _app("C")))
        out = cat.swapped(0, 1)
        assert [a.name for a in out] == ["B", "A", "C"]

    def test_leaves_original_untouched(self):
        cat = AppCatalog((_app("A"), _app("B")))
        cat.swapped(0, 1)
        assert [a.name for a in cat] == ["A", "B"]


class TestWithColor:
    def test_recolours_one_app(self):
        cat = AppCatalog((_app("A"), _app("B")))
        out = cat.with_color(1, "#ff0000")
        assert out[1].color == "#ff0000"
        assert out[0].color == _app("A").color

    def test_leaves_original_untouched(self):
        cat = AppCatalog((_app("A"),))
        cat.with_color(0, "#ff0000")
        assert cat[0].color == _app("A").color


class TestWithRecallTrigger:
    def test_sets_trigger_on_one_app(self):
        from domain.input.vocabulary import Trigger
        cat = AppCatalog((_app("A"), _app("B")))
        out = cat.with_recall_trigger(0, Trigger.HOME_HOLD)
        assert out[0].recall_menu_trigger == Trigger.HOME_HOLD
        assert out[1].recall_menu_trigger == _app("B").recall_menu_trigger

    def test_leaves_original_untouched(self):
        from domain.input.vocabulary import Trigger
        cat = AppCatalog((_app("A"),))
        cat.with_recall_trigger(0, Trigger.HOME_HOLD)
        assert cat[0].recall_menu_trigger == _app("A").recall_menu_trigger


class TestWithMinimizeOnLaunch:
    def test_sets_the_choice_on_one_app(self):
        cat = AppCatalog((_app("A"), _app("B")))
        out = cat.with_minimize_on_launch(1, True)
        assert (out[0].minimizes_on_launch, out[1].minimizes_on_launch) == (False, True)


class TestAppended:
    def test_adds_app_at_end(self):
        cat = AppCatalog((_app("A"),))
        out = cat.appended(_app("B"))
        assert [a.name for a in out] == ["A", "B"]

    def test_leaves_original_untouched(self):
        cat = AppCatalog((_app("A"),))
        cat.appended(_app("B"))
        assert [a.name for a in cat] == ["A"]


class TestRemoved:
    def test_drops_app_at_index(self):
        cat = AppCatalog((_app("A"), _app("B"), _app("C")))
        out = cat.removed(1)
        assert [a.name for a in out] == ["A", "C"]

    def test_leaves_original_untouched(self):
        cat = AppCatalog((_app("A"), _app("B")))
        cat.removed(0)
        assert [a.name for a in cat] == ["A", "B"]


class TestSequenceBehaviour:
    def test_is_a_sequence(self):
        assert isinstance(AppCatalog(), Sequence)

    def test_index_len_iterate(self):
        cat = AppCatalog((_app("A"), _app("B")))
        assert len(cat) == 2
        assert cat[0].name == "A"
        assert cat[1].name == "B"
        assert [a.name for a in cat] == ["A", "B"]

    def test_default_is_empty(self):
        assert len(AppCatalog()) == 0
