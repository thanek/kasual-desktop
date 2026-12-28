"""KWin: the window list it reports, the scripts acting on windows, and what they leave behind."""

import json
import os
import sys
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="KWin adapter")

from PyQt6.QtDBus import QDBusMessage  # noqa: E402

from infrastructure.kde import kwin_scripts  # noqa: E402
from infrastructure.kde.wm import window_manager  # noqa: E402
from infrastructure.kde.wm.window_manager import KWinWindowManager, to_window  # noqa: E402

_PID_TREE = "infrastructure.linux.wm.base.expand_pid_tree"


class FakeScripting:
    def __init__(self):
        self.loaded = {}
        self.accepts = True

    def call(self, method, *args):
        reply = MagicMock()
        reply.type.return_value = QDBusMessage.MessageType.ReplyMessage
        if method == "loadScript" and not self.accepts:
            reply.type.return_value = QDBusMessage.MessageType.ErrorMessage
        elif method == "loadScript":
            path, plugin = args
            with open(path, encoding="utf-8") as script:
                self.loaded[plugin] = script.read()
        elif method == "unloadScript":
            self.loaded.pop(args[0], None)
        return reply

    def only_script(self):
        (script,) = self.loaded.values()
        return script


@pytest.fixture
def scripting(tmp_path, monkeypatch):
    monkeypatch.setattr(kwin_scripts.tempfile, "tempdir", str(tmp_path))
    fake = FakeScripting()
    with patch.object(kwin_scripts, "QDBusInterface", return_value=fake), \
         patch.object(window_manager.QDBusConnection, "sessionBus", return_value=MagicMock()):
        yield fake


@pytest.fixture
def wm(qapp, scripting):
    manager = KWinWindowManager()
    yield manager
    manager.close()


def _entry(window_id, pid, **reported):
    return {"id": window_id, "title": window_id, "pid": pid, "minimized": False, **reported}


@pytest.mark.parametrize("reported, in_sight", [
    ({"minimized": False}, True),
    ({"minimized": True}, False),
    ({}, False),
])
def test_only_a_window_reported_unminimized_is_in_sight(reported, in_sight):
    assert to_window({"id": "{u}", "pid": 1, **reported}).in_sight is in_sight


class TestListing:
    def test_the_reported_list_is_published_without_our_own_windows(self, wm):
        seen = []
        wm.on_windows_updated(seen.append)
        wm.refresh_now()
        wm._host.receive(json.dumps([_entry("{a}", 1), _entry("{b}", os.getpid())]))
        assert [w.id for w in wm.cached_windows()] == ["{a}"]
        assert seen == [wm.cached_windows()]

    def test_one_listing_at_a_time(self, wm, scripting):
        wm.refresh_now()
        wm.refresh_now()
        assert len(scripting.loaded) == 1

    def test_an_answered_listing_leaves_nothing_behind(self, wm, scripting, tmp_path):
        wm.refresh_now()
        wm._host.receive("[]")
        assert scripting.loaded == {} and list(tmp_path.iterdir()) == []

    def test_after_a_timeout_the_late_answer_is_ignored_and_a_new_listing_may_start(
            self, wm, scripting):
        wm.refresh_now()
        wm._give_up_on_the_listing()
        wm._host.receive(json.dumps([_entry("{late}", 1)]))
        assert wm.cached_windows() == []
        wm.refresh_now()
        assert len(scripting.loaded) == 1

    def test_a_refused_script_does_not_block_the_next_listing(self, wm, scripting, tmp_path):
        scripting.accepts = False
        wm.refresh_now()
        assert list(tmp_path.iterdir()) == []
        scripting.accepts = True
        wm.refresh_now()
        assert len(scripting.loaded) == 1


def test_closing_unloads_every_script_and_deletes_its_file(wm, scripting, tmp_path):
    wm.start_periodic_refresh()
    wm.activate_window("{a}")
    assert scripting.loaded
    wm.close()
    assert scripting.loaded == {} and list(tmp_path.iterdir()) == []


_FAKE_WORKSPACE = """
var log = [];
var windows = [["{a}", 10], ["{b}", 11], ["{c}", 99]].map(function (entry) {
    return { internalId: entry[0], pid: entry[1], minimized: null,
             closeWindow: function () { log.push("close " + entry[0]); } };
});
var workspace = {
    windowList: function () { return windows; },
    raiseWindow: function (w) { log.push("raise " + w.internalId); },
    set activeWindow(w) { log.push("activate " + w.internalId); }
};
"""


class TestOperations:
    @pytest.fixture
    def effects(self, scripting):
        qml = pytest.importorskip("PyQt6.QtQml")

        def run():
            engine = qml.QJSEngine()
            for source in (_FAKE_WORKSPACE, scripting.only_script()):
                result = engine.evaluate(source)
                assert not result.isError(), result.toString()
            log, minimized = json.loads(engine.evaluate(
                "JSON.stringify([log, windows.map(function (w) { return w.minimized; })])"
            ).toString())
            return log, minimized
        return run

    @pytest.mark.parametrize("operation, log, minimized", [
        ("activate_window", ["activate {b}"], False),
        ("close_window", ["close {b}"], None),
        ("put_away_window", [], True),
        ("bring_back_window", [], False),
    ])
    def test_a_single_window(self, wm, effects, operation, log, minimized):
        getattr(wm, operation)("{b}")
        assert effects() == (log, [None, minimized, None])

    @pytest.mark.parametrize("operation, log, minimized", [
        ("activate_windows_for_pids", ["activate {a}", "activate {b}"], False),
        ("minimize_windows_for_pids", [], True),
    ])
    def test_a_process_tree_past_the_window_cache(self, wm, effects, operation, log, minimized):
        with patch(_PID_TREE, return_value={10, 11}):
            getattr(wm, operation)({10})
        assert wm.cached_windows() == []
        assert effects() == (log, [minimized, minimized, None])

    def test_no_processes_no_script(self, wm, scripting):
        with patch(_PID_TREE, return_value=set()):
            wm.minimize_windows_for_pids(set())
        assert scripting.loaded == {}

    def test_raising_ourselves_takes_no_focus(self, wm, effects):
        wm._our_pid = 99
        wm.raise_self()
        assert effects() == (["raise {c}"], [None, None, False])


class TestSteamFocus:
    def test_is_watched_while_an_app_has_the_screen(self, wm):
        wm.screen_given_to_app()
        assert wm._steam_focus.is_watching()
        wm.raise_self()
        assert not wm._steam_focus.is_watching()

    def test_is_watched_again_once_the_menu_closes(self, wm):
        wm.screen_given_to_app()
        wm.keyboard_lent_to_menu()
        assert not wm._steam_focus.is_watching()
        wm.keyboard_back_from_menu()
        assert wm._steam_focus.is_watching()

    @pytest.mark.parametrize("resource_class, is_open", [("steam", True), ("steam_app_620", False)])
    def test_steam_is_known_by_its_own_window(self, wm, resource_class, is_open):
        wm._request_list_refresh()
        wm._on_list([_entry("{w}", 41, resourceClass=resource_class)])
        assert wm._steam_is_open() is is_open
