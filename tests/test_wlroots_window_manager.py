"""Tests for the wlroots window managers (Sway, Hyprland) and their shared base.

The OS layer is mocked: ``_run_json`` returns canned ``swaymsg``/``hyprctl`` JSON
and ``_run`` captures the emitted CLI commands, so no compositor is contacted.
"""

import time
from unittest.mock import call, patch

import pytest

from domain.catalog.window import Window
from infrastructure.wlroots.wm.hyprland import HyprlandWindowManager
from infrastructure.wlroots.wm.sway import SwayWindowManager


def _con(con_id, pid, name, app_id, focused=False, x11_class=None):
    node = {
        "type": "con", "id": con_id, "pid": pid, "name": name,
        "focused": focused, "nodes": [], "floating_nodes": [],
    }
    node["app_id"] = app_id
    if x11_class is not None:
        node["window_properties"] = {"class": x11_class}
    return node


def _sway_tree(cons):
    return {
        "type": "root", "nodes": [
            {"type": "output", "nodes": [
                {"type": "workspace", "name": "1", "pid": None,
                 "nodes": cons, "floating_nodes": []},
            ], "floating_nodes": []},
        ], "floating_nodes": [],
    }


# ── Sway ─────────────────────────────────────────────────────────────────────

class TestSwayEnumWindows:
    def test_maps_view_to_window(self, qapp):
        wm = SwayWindowManager()
        tree = _sway_tree([_con(5, 1000, "Firefox", "firefox", focused=True)])
        with patch.object(wm, "_run_json", return_value=tree):
            result = wm._enum_windows()
        assert len(result) == 1
        w = result[0]
        assert (w.id, w.title, w.pid, w.active, w.resource_class) == (
            "5", "Firefox", 1000, True, "firefox")

    def test_xwayland_class_used_when_no_app_id(self, qapp):
        wm = SwayWindowManager()
        tree = _sway_tree([_con(6, 2000, "Game", None, x11_class="steam_app_1")])
        with patch.object(wm, "_run_json", return_value=tree):
            result = wm._enum_windows()
        assert result[0].resource_class == "steam_app_1"

    def test_skips_containers_without_identity(self, qapp):
        wm = SwayWindowManager()
        tree = _sway_tree([_con(7, 3000, "bare", None)])
        with patch.object(wm, "_run_json", return_value=tree):
            assert wm._enum_windows() == []

    def test_skips_own_pid(self, qapp):
        wm = SwayWindowManager()
        wm._our_pid = 4242
        tree = _sway_tree([_con(8, 4242, "Kasual", "kasual")])
        with patch.object(wm, "_run_json", return_value=tree):
            assert wm._enum_windows() == []

    def test_empty_on_query_failure(self, qapp):
        wm = SwayWindowManager()
        with patch.object(wm, "_run_json", return_value=None):
            assert wm._enum_windows() == []


class TestSwayOps:
    def _seed(self, wm, entries):
        wm._cache = {
            str(cid): Window(id=str(cid), title="", pid=pid, resource_class="x")
            for cid, pid in entries
        }

    def test_activate_and_close(self, qapp):
        wm = SwayWindowManager()
        with patch.object(wm, "_run") as run:
            wm.activate_window("5")
            wm.close_window("5")
        run.assert_any_call(["swaymsg", "[con_id=5] focus"])
        run.assert_any_call(["swaymsg", "[con_id=5] kill"])

    def test_minimize_maps_to_scratchpad_over_expanded_pids(self, qapp):
        wm = SwayWindowManager()
        self._seed(wm, [(5, 1000), (6, 1001), (7, 2000)])
        with patch("infrastructure.linux.wm.base.expand_pid_tree",
                   return_value={1000, 1001}), \
             patch.object(wm, "_run") as run:
            wm.minimize_windows_for_pids({1000})
        moved = {c.args[0][1] for c in run.call_args_list}
        assert moved == {"[con_id=5] move scratchpad", "[con_id=6] move scratchpad"}

    def test_activate_for_pids_focuses_matches(self, qapp):
        wm = SwayWindowManager()
        self._seed(wm, [(5, 1000), (7, 2000)])
        with patch("infrastructure.linux.wm.base.expand_pid_tree",
                   return_value={1000}), \
             patch.object(wm, "_run") as run:
            wm.activate_windows_for_pids({1000})
        run.assert_called_once_with(["swaymsg", "[con_id=5] focus"])

    def test_raise_for_pid_exact_no_expansion(self, qapp):
        wm = SwayWindowManager()
        self._seed(wm, [(5, 1000), (6, 1000), (7, 2000)])
        with patch.object(wm, "_run") as run:
            wm.raise_windows_for_pid_exact(1000)
        focused = {c.args[0][1] for c in run.call_args_list}
        assert focused == {"[con_id=5] focus", "[con_id=6] focus"}


class TestSwayLauncherFocusFollow:
    def _arm(self, wm, pids):
        with patch("infrastructure.linux.wm.base.expand_pid_tree", return_value=pids), \
             patch.object(wm, "_run"):
            wm.activate_windows_for_pids(pids)

    def _refresh_with(self, wm, windows):
        with patch("infrastructure.linux.wm.base.expand_pid_tree",
                   return_value={w.pid for w in windows}), \
             patch.object(wm, "_enum_windows", return_value=windows), \
             patch.object(wm, "_run") as run:
            wm._do_refresh()
        return run

    def test_focuses_launcher_mapped_behind_fullscreen(self, qapp):
        wm = SwayWindowManager()
        self._arm(wm, {1000})
        big = Window(id="5", title="Big Picture", pid=1000, active=True,
                     fullscreen=True, resource_class="steam")
        launcher = Window(id="9", title="REDlauncher", pid=1000,
                          active=False, resource_class="launcher")
        run = self._refresh_with(wm, [big, launcher])
        run.assert_called_once_with(["swaymsg", "[con_id=9] focus"])
        wm._stop_follow()

    def test_stops_once_focus_lands_inside_app(self, qapp):
        wm = SwayWindowManager()
        self._arm(wm, {1000})
        launcher = Window(id="9", title="REDlauncher", pid=1000,
                          active=True, resource_class="launcher")
        run = self._refresh_with(wm, [launcher])
        run.assert_not_called()
        assert not wm._follow_timer.isActive()

    def test_waits_while_only_fullscreen_holder_present(self, qapp):
        wm = SwayWindowManager()
        self._arm(wm, {1000})
        big = Window(id="5", title="Big Picture", pid=1000, active=True,
                     fullscreen=True, resource_class="steam")
        run = self._refresh_with(wm, [big])
        run.assert_not_called()
        assert wm._follow_timer.isActive()
        wm._stop_follow()

    def test_deadline_stops_follow(self, qapp):
        wm = SwayWindowManager()
        self._arm(wm, {1000})
        wm._follow_deadline = time.monotonic() - 1
        big = Window(id="5", title="Big Picture", pid=1000, active=True,
                     fullscreen=True, resource_class="steam")
        launcher = Window(id="9", title="REDlauncher", pid=1000,
                          active=False, resource_class="launcher")
        run = self._refresh_with(wm, [big, launcher])
        run.assert_not_called()
        assert not wm._follow_timer.isActive()


# ── Hyprland ─────────────────────────────────────────────────────────────────

def _client(address, pid, cls, title):
    return {"address": address, "pid": pid, "class": cls, "title": title}


class TestHyprlandEnumWindows:
    def test_maps_client_and_marks_active(self, qapp):
        wm = HyprlandWindowManager()
        clients = [_client("0x1", 1000, "firefox", "Firefox"),
                   _client("0x2", 2000, "mpv", "Video")]
        with patch.object(wm, "_run_json",
                          side_effect=[clients, {"address": "0x2"}, []]):
            result = wm._enum_windows()
        by_id = {w.id: w for w in result}
        assert by_id["0x1"].active is False
        assert by_id["0x2"].active is True
        assert by_id["0x1"].resource_class == "firefox"

    def test_skips_classless_and_own_pid(self, qapp):
        wm = HyprlandWindowManager()
        wm._our_pid = 4242
        clients = [_client("0x1", 2000, "", "noclass"),
                   _client("0x2", 4242, "kasual", "self")]
        with patch.object(wm, "_run_json", side_effect=[clients, {}, []]):
            assert wm._enum_windows() == []

    def test_empty_on_query_failure(self, qapp):
        wm = HyprlandWindowManager()
        with patch.object(wm, "_run_json", return_value=None):
            assert wm._enum_windows() == []


def _seed(wm, entries):
    wm._cache = {
        addr: Window(id=addr, title="", pid=pid, resource_class="x")
        for addr, pid in entries
    }


def _pid_tree(pids):
    return patch("infrastructure.linux.wm.base.expand_pid_tree", return_value=pids)


def _hyprland(speaks_lua):
    wm = HyprlandWindowManager()
    wm._speaks_lua = speaks_lua
    return wm


_LEGACY_SYNTAX_IN_LUA_MODE = (
    'error: 3 [string "return hl.dispatch(focuswindow address:0x1)"]:1: '
    "')' expected near 'address'")


class TestHyprlandLegacyOps:
    def test_activating_the_tiles_windows_fullscreens_a_windowed_one(self, qapp):
        wm = _hyprland(speaks_lua=False)
        _seed(wm, [("0x1", 1000)])
        with _pid_tree({1000}), \
             patch.object(wm, "_run_json", return_value=[{"address": "0x1", "fullscreen": 0}]), \
             patch.object(wm, "_run") as run:
            wm.activate_windows_for_pids({1000})
        run.assert_called_once_with(
            ["hyprctl", "--batch",
             "dispatch focuswindow address:0x1 ; dispatch fullscreen 0"])

    def test_activating_the_tiles_windows_only_focuses_a_fullscreen_one(self, qapp):
        wm = _hyprland(speaks_lua=False)
        _seed(wm, [("0x1", 1000)])
        with _pid_tree({1000}), \
             patch.object(wm, "_run_json", return_value=[{"address": "0x1", "fullscreen": 2}]), \
             patch.object(wm, "_run") as run:
            wm.activate_windows_for_pids({1000})
        run.assert_called_once_with(["hyprctl", "dispatch", "focuswindow address:0x1"])

    def test_activating_a_window_only_focuses_it(self, qapp):
        wm = _hyprland(speaks_lua=False)
        with patch.object(wm, "_run") as run:
            wm.activate_window("0x1")
        run.assert_called_once_with(["hyprctl", "dispatch", "focuswindow address:0x1"])

    def test_close(self, qapp):
        wm = _hyprland(speaks_lua=False)
        with patch.object(wm, "_run") as run:
            wm.close_window("0x1")
        run.assert_called_once_with(["hyprctl", "dispatch", "closewindow address:0x1"])

    def test_minimize_maps_to_special_workspace(self, qapp):
        wm = _hyprland(speaks_lua=False)
        _seed(wm, [("0x1", 1000), ("0x2", 2000)])
        with patch("infrastructure.linux.wm.base.expand_pid_tree",
                   return_value={1000}), \
             patch.object(wm, "_run") as run:
            wm.minimize_windows_for_pids({1000})
        run.assert_called_once_with(
            ["hyprctl", "dispatch", "movetoworkspacesilent special:kasual,address:0x1"])


class TestHyprlandLuaOps:
    def test_activating_the_tiles_windows_sets_fullscreen_without_asking_its_state(self, qapp):
        wm = _hyprland(speaks_lua=True)
        _seed(wm, [("0x1", 1000)])
        with _pid_tree({1000}), \
             patch.object(wm, "_run_json") as query, \
             patch.object(wm, "_run_reply", return_value="ok\n\n\nok") as reply:
            wm.activate_windows_for_pids({1000})
        query.assert_not_called()
        reply.assert_called_once_with(
            ["hyprctl", "--batch",
             'dispatch hl.dsp.focus({ window = "address:0x1" }) ; '
             'dispatch hl.dsp.window.fullscreen({ window = "address:0x1", action = "set" })'])

    def test_activating_a_window_only_focuses_it(self, qapp):
        wm = _hyprland(speaks_lua=True)
        with patch.object(wm, "_run_reply", return_value="ok") as reply:
            wm.activate_window("0x1")
        reply.assert_called_once_with(
            ["hyprctl", "dispatch", 'hl.dsp.focus({ window = "address:0x1" })'])

    def test_close(self, qapp):
        wm = _hyprland(speaks_lua=True)
        with patch.object(wm, "_run_reply", return_value="ok") as reply:
            wm.close_window("0x1")
        reply.assert_called_once_with(
            ["hyprctl", "dispatch", 'hl.dsp.window.close({ window = "address:0x1" })'])

    def test_minimize_moves_to_special_workspace_without_following(self, qapp):
        wm = _hyprland(speaks_lua=True)
        _seed(wm, [("0x1", 1000)])
        with patch("infrastructure.linux.wm.base.expand_pid_tree",
                   return_value={1000}), \
             patch.object(wm, "_run_reply", return_value="ok") as reply:
            wm.minimize_windows_for_pids({1000})
        reply.assert_called_once_with(
            ["hyprctl", "dispatch",
             'hl.dsp.window.move({ window = "address:0x1", '
             'workspace = "special:kasual", follow = false })'])

    def test_raise_focuses(self, qapp):
        wm = _hyprland(speaks_lua=True)
        _seed(wm, [("0x1", 1000)])
        with patch.object(wm, "_run_reply", return_value="ok") as reply:
            wm.raise_windows_for_pid_exact(1000)
        reply.assert_called_once_with(
            ["hyprctl", "dispatch", 'hl.dsp.focus({ window = "address:0x1" })'])


_MONITOR_4K_AT_2X = {"width": 3840, "height": 2160, "scale": 2, "x": 0, "y": 0,
                     "transform": 0, "activeWorkspace": {"id": 1}}


def _game(address="0x1", *, floating=True, xwayland=True, fullscreen=0,
          fullscreen_client=0, at=(0, 0), size=(1920, 1080)):
    return {"address": address, "pid": 1000, "class": "steam_app_1", "title": "Game",
            "floating": floating, "xwayland": xwayland, "fullscreen": fullscreen,
            "fullscreenClient": fullscreen_client, "at": list(at), "size": list(size),
            "workspace": {"id": 1}}


def _refresh(wm, clients, active="0x1"):
    with patch.object(wm, "_run_json",
                      side_effect=[clients, {"address": active}, [_MONITOR_4K_AT_2X]]):
        wm._do_refresh()


class TestHyprlandCoversScreen:
    def test_a_window_on_a_scaled_monitors_logical_rect_covers_it(self, qapp):
        wm = _hyprland(speaks_lua=False)
        with patch.object(wm, "_run"):
            _refresh(wm, [_game()])
        assert wm.cached_windows()[0].covers_screen is True

    def test_a_smaller_window_does_not(self, qapp):
        wm = _hyprland(speaks_lua=False)
        with patch.object(wm, "_run"):
            _refresh(wm, [_game(size=(1280, 720))])
        assert wm.cached_windows()[0].covers_screen is False

    def test_a_rotated_monitor_swaps_its_sides(self, qapp):
        wm = _hyprland(speaks_lua=False)
        rotated = dict(_MONITOR_4K_AT_2X, transform=1)
        with patch.object(wm, "_run"), \
             patch.object(wm, "_run_json",
                          side_effect=[[_game(size=(1080, 1920))], {}, [rotated]]):
            wm._do_refresh()
        assert wm.cached_windows()[0].covers_screen is True


class TestHyprlandFullscreensBorderlessWineWindows:
    def test_the_active_one_gets_fullscreen_once(self, qapp):
        wm = _hyprland(speaks_lua=False)
        with patch.object(wm, "_run") as run:
            _refresh(wm, [_game()])
            _refresh(wm, [_game()])
        run.assert_called_once_with(["hyprctl", "dispatch", "fullscreen 0"])

    def test_in_lua_it_names_the_window(self, qapp):
        wm = _hyprland(speaks_lua=True)
        with patch.object(wm, "_run_reply", return_value="ok") as reply:
            _refresh(wm, [_game()])
        reply.assert_called_once_with(
            ["hyprctl", "dispatch",
             'hl.dsp.window.fullscreen({ window = "address:0x1", action = "set" })'])

    def test_a_window_reopened_at_the_same_address_gets_it_again(self, qapp):
        wm = _hyprland(speaks_lua=False)
        with patch.object(wm, "_run") as run:
            _refresh(wm, [_game()])
            _refresh(wm, [])
            _refresh(wm, [_game()])
        assert run.call_count == 2

    @pytest.mark.parametrize("game, active", [
        (_game(), "0x2"),
        (_game(floating=False), "0x1"),
        (_game(xwayland=False), "0x1"),
        (_game(fullscreen=2, fullscreen_client=2), "0x1"),
        (_game(fullscreen_client=2), "0x1"),
        (_game(size=(1280, 720)), "0x1"),
    ], ids=["inactive", "tiled", "native-wayland", "fullscreen", "asked-for-it", "smaller"])
    def test_others_are_left_alone(self, qapp, game, active):
        wm = _hyprland(speaks_lua=False)
        with patch.object(wm, "_run") as run:
            _refresh(wm, [game], active=active)
        run.assert_not_called()


class TestHyprlandDispatchSyntaxDetection:
    @pytest.mark.parametrize("reply", [
        "ok",
        "warning: =[C]:-1: hl.focus: window not found",
        "ok\n\n\nwarning: =[C]:-1: hl.window.fullscreen: no target",
    ])
    def test_lua_reply_settles_on_lua(self, qapp, reply):
        wm = HyprlandWindowManager()
        with patch.object(wm, "_run_reply", return_value=reply), \
             patch.object(wm, "_run") as legacy:
            wm.close_window("0x1")
        legacy.assert_not_called()
        assert wm._speaks_lua is True

    @pytest.mark.parametrize("reply", ["Invalid dispatcher", _LEGACY_SYNTAX_IN_LUA_MODE])
    def test_other_reply_falls_back_to_legacy_and_stays_there(self, qapp, reply):
        wm = HyprlandWindowManager()
        with patch.object(wm, "_run_reply", return_value=reply) as lua, \
             patch.object(wm, "_run") as legacy:
            wm.close_window("0x1")
            wm.close_window("0x2")
        lua.assert_called_once()
        assert legacy.call_args_list == [
            call(["hyprctl", "dispatch", "closewindow address:0x1"]),
            call(["hyprctl", "dispatch", "closewindow address:0x2"]),
        ]

    def test_batch_of_oks_logs_no_warning(self, qapp, caplog):
        wm = _hyprland(speaks_lua=True)
        _seed(wm, [("0x1", 1000)])
        with _pid_tree({1000}), \
             patch.object(wm, "_run_reply", return_value="ok\n\n\nok"):
            wm.activate_windows_for_pids({1000})
        assert "WARNING" not in [r.levelname for r in caplog.records]

    def test_missed_target_logs_a_warning(self, qapp, caplog):
        wm = _hyprland(speaks_lua=True)
        with patch.object(wm, "_run_reply",
                          return_value="warning: =[C]:-1: hl.focus: window not found"):
            wm.close_window("0xdead")
        assert "window not found" in caplog.text

    def test_no_reply_decides_nothing(self, qapp):
        wm = HyprlandWindowManager()
        with patch.object(wm, "_run_reply", return_value=""), \
             patch.object(wm, "_run") as legacy:
            wm.close_window("0x1")
        legacy.assert_called_once()
        assert wm._speaks_lua is None


# ── shared base machinery ────────────────────────────────────────────────────

class TestBaseMachinery:
    def test_do_refresh_updates_cache_and_emits(self, qapp):
        wm = SwayWindowManager()
        received = []
        wm.on_windows_updated(received.append)
        wins = [Window(id="1", title="A", pid=100, active=True, resource_class="a")]
        with patch.object(wm, "_enum_windows", return_value=wins):
            wm._do_refresh()
        assert wm.get_active_window_id() == "1"
        assert wm.cached_windows()[0].title == "A"
        assert wm.get_cached_title("1") == "A"
        assert wm.window_exists("1") and not wm.window_exists("2")
        assert received == [wins]

    def test_refresh_dedup(self, qapp):
        wm = SwayWindowManager()
        wm._refresh_pending = True
        with patch("infrastructure.common.qt.polling_window_manager.QTimer") as qtimer:
            wm._request_list_refresh()
        qtimer.singleShot.assert_not_called()

    def test_close_stops_refresh(self, qapp):
        wm = SwayWindowManager()
        with patch.object(wm, "stop_refresh") as stop:
            wm.close()
        stop.assert_called_once()

    def test_raise_self_is_noop(self, qapp):
        wm = SwayWindowManager()
        with patch.object(wm, "_run") as run:
            wm.raise_self()
        run.assert_not_called()

    def test_run_json_degrades_to_none_on_bad_json(self, qapp):
        wm = SwayWindowManager()
        with patch("infrastructure.wlroots.wm.base.subprocess.run") as run:
            run.return_value.stdout = "not json"
            assert wm._run_json(["swaymsg", "-t", "get_tree"]) is None

    def test_run_json_degrades_to_none_on_subprocess_error(self, qapp):
        import subprocess
        wm = SwayWindowManager()
        with patch("infrastructure.wlroots.wm.base.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("swaymsg", 2.0)):
            assert wm._run_json(["swaymsg", "-t", "get_tree"]) is None


def _sway_workspaces(*workspaces):
    return {"type": "root", "nodes": [
        {"type": "output", "nodes": list(workspaces), "floating_nodes": []},
    ], "floating_nodes": []}


def _workspace(name, visible, tiled=(), floating=()):
    return {"type": "workspace", "name": name, "visible": visible,
            "nodes": list(tiled), "floating_nodes": list(floating)}


class TestSwayForeignWindows:
    def _enumerated(self, tree):
        wm = SwayWindowManager()
        with patch.object(wm, "_run_json", return_value=tree):
            windows = {w.id: w for w in wm._enum_windows()}
        return wm, windows

    def test_only_windows_on_a_visible_workspace_are_in_sight(self):
        _, windows = self._enumerated(_sway_workspaces(
            _workspace("1", True, tiled=[_con(5, 1000, "Files", "nautilus")]),
            _workspace("2", False, tiled=[_con(6, 1001, "Mail", "thunderbird")]),
            _workspace("__i3_scratch", False, floating=[_con(7, 1002, "Notes", "gedit")]),
        ))
        assert {i: w.in_sight for i, w in windows.items()} == {"5": True, "6": False, "7": False}

    def test_a_tiled_window_goes_back_to_its_workspace_tiled(self):
        wm, _ = self._enumerated(_sway_workspaces(
            _workspace("web", True, tiled=[_con(5, 1000, "Files", "nautilus")])))
        with patch.object(wm, "_run") as run:
            wm.put_away_window("5")
            wm.bring_back_window("5")
        assert [c.args[0][1] for c in run.call_args_list] == [
            "[con_id=5] move scratchpad",
            '[con_id=5] move container to workspace "web", floating disable',
        ]

    def test_a_floating_window_goes_back_floating(self):
        wm, _ = self._enumerated(_sway_workspaces(
            _workspace("1", True, floating=[_con(5, 1000, "Files", "nautilus")])))
        with patch.object(wm, "_run") as run:
            wm.put_away_window("5")
            wm.bring_back_window("5")
        assert run.call_args_list[-1].args[0][1] == '[con_id=5] move container to workspace "1"'

    def test_a_window_it_never_put_away_stays_where_it_is(self):
        wm = SwayWindowManager()
        with patch.object(wm, "_run") as run:
            wm.bring_back_window("5")
        run.assert_not_called()


class TestHyprlandForeignWindows:
    def _enumerated(self, clients, monitors):
        wm = _hyprland(speaks_lua=False)
        with patch.object(wm, "_run_json", side_effect=[clients, {}, monitors]):
            windows = {w.id: w for w in wm._enum_windows()}
        return wm, windows

    @staticmethod
    def _client_on(address, workspace_id):
        return {**_client(address, 1000, "nautilus", "Files"),
                "workspace": {"id": workspace_id}}

    def test_only_windows_on_a_shown_workspace_are_in_sight(self):
        _, windows = self._enumerated(
            [self._client_on("0x1", 1), self._client_on("0x2", 2)],
            [{"activeWorkspace": {"id": 1}}])
        assert (windows["0x1"].in_sight, windows["0x2"].in_sight) == (True, False)

    def test_a_window_goes_back_to_the_workspace_it_left(self):
        wm, _ = self._enumerated([self._client_on("0x1", 3)], [{"activeWorkspace": {"id": 3}}])
        with patch.object(wm, "_run") as run:
            wm.put_away_window("0x1")
            wm.bring_back_window("0x1")
        assert [c.args[0][2] for c in run.call_args_list] == [
            "movetoworkspacesilent special:kasual,address:0x1",
            "movetoworkspacesilent 3,address:0x1",
        ]
