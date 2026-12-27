import sys
from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtDBus import QDBusMessage

from domain.input.gamepad_events import GamepadConnected, GamepadDisconnected
from domain.input.pointer_hiding import UncontrolledPointer
from domain.shared.event_emitter import EventEmitter
from infrastructure.linux.input import extension_pointer_hiding
from infrastructure.linux.input.extension_pointer_hiding import (
    NAME_OWNED_WHILE_THE_IDLE_POINTER_HIDES, ExtensionPointerHiding,
)
from infrastructure.kde.input import pointer_hiding as kde_pointer
from infrastructure.kde.input.pointer_hiding import (
    EFFECT_GROUP, ENABLED_BY_USER, HIDE_CURSOR_EFFECT, IDLE_SECONDS, INACTIVITY_DURATION,
    PLUGINS_GROUP, SET_BY_KASUAL_DESKTOP, KwinPointerHiding,
)
from infrastructure.linux.backend import backend_for
from infrastructure.linux.compositor import Compositor
from infrastructure.wlroots.input import hyprland_pointer_hiding as hyprland_pointer
from infrastructure.wlroots.input import sway_pointer_hiding as sway_pointer
from infrastructure.wlroots.input.hyprland_pointer_hiding import HyprlandPointerHiding
from infrastructure.wlroots.input.sway_pointer_hiding import (
    SwayPointerHiding, users_hide_cursor,
)
from session import hide_idle_pointer_while_a_gamepad_drives


class FakeGamepad:
    def __init__(self):
        self.connected = EventEmitter()
        self.disconnected = EventEmitter()
        self.on_connected = self.connected.subscribe
        self.on_disconnected = self.disconnected.subscribe


class RecordingPointer(UncontrolledPointer):
    def __init__(self):
        self.calls = []

    def hide_while_idle(self):
        self.calls.append("hide")

    def keep_visible(self):
        self.calls.append("show")


class TestGamepadWiring:
    def test_pointer_hides_only_while_the_gamepad_is_connected(self):
        app, gamepad, pointer = MagicMock(), FakeGamepad(), RecordingPointer()
        hide_idle_pointer_while_a_gamepad_drives(app, gamepad, pointer)
        assert pointer.calls == []
        gamepad.connected.emit(GamepadConnected())
        gamepad.disconnected.emit(GamepadDisconnected())
        assert pointer.calls == ["hide", "show"]

    def test_pointer_is_shown_again_on_quit(self):
        app, pointer = MagicMock(), RecordingPointer()
        hide_idle_pointer_while_a_gamepad_drives(app, FakeGamepad(), pointer)
        app.aboutToQuit.connect.assert_called_once_with(pointer.keep_visible)


class TestExtensionPointerHiding:
    def test_hiding_is_asked_for_by_owning_the_name(self):
        with patch.object(extension_pointer_hiding.QDBusConnection, "sessionBus") as bus:
            ExtensionPointerHiding().hide_while_idle()
            ExtensionPointerHiding().keep_visible()
        bus.return_value.registerService.assert_called_once_with(
            NAME_OWNED_WHILE_THE_IDLE_POINTER_HIDES)
        bus.return_value.unregisterService.assert_called_once_with(
            NAME_OWNED_WHILE_THE_IDLE_POINTER_HIDES)


def _reply(value):
    reply = MagicMock()
    reply.type.return_value = QDBusMessage.MessageType.ReplyMessage
    reply.arguments.return_value = [value]
    return reply


class FakeEffects:
    def __init__(self, loaded=False, loadable=True):
        self.loaded = loaded
        self.loadable = loadable
        self.calls = []

    def call(self, method, effect):
        assert effect == HIDE_CURSOR_EFFECT
        self.calls.append(method)
        if method == "isEffectLoaded":
            return _reply(self.loaded)
        if method == "loadEffect":
            self.loaded = self.loadable
            return _reply(self.loadable)
        if method == "unloadEffect":
            self.loaded = False
        return _reply(None)

    def changes(self):
        return [c for c in self.calls if c != "isEffectLoaded"]


class FakeKwinRc:
    def __init__(self, **entries):
        self.entries = {tuple(key.split(".")): value for key, value in entries.items()}

    def read(self, group, key):
        return self.entries.get((group, key), "")

    def write(self, group, key, value):
        self.entries[(group, key)] = value

    def delete(self, group, key):
        self.entries.pop((group, key), None)

    def duration(self):
        return self.read(EFFECT_GROUP, INACTIVITY_DURATION)

    def mark(self):
        return self.read(EFFECT_GROUP, SET_BY_KASUAL_DESKTOP)


DURATION = f"{EFFECT_GROUP}.{INACTIVITY_DURATION}"
MARK = f"{EFFECT_GROUP}.{SET_BY_KASUAL_DESKTOP}"
ENABLED = f"{PLUGINS_GROUP}.{ENABLED_BY_USER}"


def _kwin(effects=None, **entries):
    effects, kwinrc = effects or FakeEffects(), FakeKwinRc(**entries)
    return KwinPointerHiding(effects, kwinrc), effects, kwinrc


class TestKwinPointerHiding:
    def test_loads_the_effect_with_a_short_idle_time_and_takes_both_back(self):
        pointer, effects, kwinrc = _kwin()
        pointer.hide_while_idle()
        assert (kwinrc.duration(), kwinrc.mark()) == (IDLE_SECONDS, IDLE_SECONDS)
        assert effects.loaded
        pointer.keep_visible()
        assert kwinrc.entries == {}
        assert not effects.loaded

    def test_keeps_the_idle_time_the_user_chose(self):
        pointer, _, kwinrc = _kwin(**{DURATION: "5"})
        pointer.hide_while_idle()
        pointer.keep_visible()
        assert kwinrc.entries == {(EFFECT_GROUP, INACTIVITY_DURATION): "5"}

    def test_leaves_loaded_an_effect_the_user_enabled_and_reconfigures_it(self):
        pointer, effects, kwinrc = _kwin(FakeEffects(loaded=True))
        pointer.hide_while_idle()
        pointer.keep_visible()
        assert effects.changes() == ["reconfigureEffect", "reconfigureEffect"]
        assert effects.loaded
        assert kwinrc.entries == {}

    def test_a_second_connect_or_disconnect_changes_nothing(self):
        pointer, effects, _ = _kwin()
        pointer.hide_while_idle()
        pointer.hide_while_idle()
        pointer.keep_visible()
        pointer.keep_visible()
        assert effects.changes() == ["loadEffect", "reconfigureEffect", "unloadEffect"]

    def test_an_effect_kwin_lacks_is_never_unloaded(self):
        pointer, effects, _ = _kwin(FakeEffects(loadable=False))
        pointer.hide_while_idle()
        pointer.keep_visible()
        assert "unloadEffect" not in effects.calls


class TestKwinCleanupAfterACrash:
    def test_its_own_leftover_is_removed_at_start(self):
        _, effects, kwinrc = _kwin(FakeEffects(loaded=True), **{DURATION: "1", MARK: "1"})
        assert kwinrc.entries == {}
        assert not effects.loaded

    def test_its_own_leftover_is_not_mistaken_for_the_users_choice(self):
        pointer, _, kwinrc = _kwin(**{DURATION: "1", MARK: "1"})
        pointer.hide_while_idle()
        pointer.keep_visible()
        assert kwinrc.entries == {}

    def test_a_value_the_user_changed_since_is_theirs(self):
        _, _, kwinrc = _kwin(**{DURATION: "3", MARK: "1"})
        assert kwinrc.entries == {(EFFECT_GROUP, INACTIVITY_DURATION): "3"}

    def test_an_effect_the_user_enabled_stays_loaded(self):
        _, effects, _ = _kwin(FakeEffects(loaded=True), **{DURATION: "1", MARK: "1", ENABLED: "true"})
        assert effects.loaded
        assert effects.changes() == ["reconfigureEffect"]

    def test_nothing_is_touched_without_a_leftover(self):
        _, effects, kwinrc = _kwin(FakeEffects(loaded=True), **{DURATION: "5"})
        assert effects.changes() == []
        assert kwinrc.duration() == "5"


class TestBuilder:
    @pytest.mark.parametrize("compositor", [Compositor.GNOME, Compositor.CINNAMON])
    def test_shells_with_a_helper_extension_hide_through_it(self, compositor):
        assert isinstance(backend_for(compositor).pointer_hiding(), ExtensionPointerHiding)

    def test_kde_hides_through_kwin(self):
        with patch.object(kde_pointer, "_kwin_effects"), \
                patch.object(kde_pointer, "KconfigKwinRc", return_value=FakeKwinRc()):
            assert isinstance(backend_for(Compositor.KDE).pointer_hiding(), KwinPointerHiding)

    def test_sway_hides_through_its_seat(self):
        with patch.object(sway_pointer, "SwaymsgIpc", return_value=FakeSway()):
            assert isinstance(backend_for(Compositor.SWAY).pointer_hiding(), SwayPointerHiding)

    def test_hyprland_hides_through_its_cursor_timeout(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
        with patch.object(hyprland_pointer, "HyprctlCursor", return_value=FakeHyprlandCursor()):
            assert isinstance(backend_for(Compositor.HYPRLAND).pointer_hiding(), HyprlandPointerHiding)

    @pytest.mark.parametrize(
        "compositor",
        [c for c in Compositor
         if c not in (Compositor.GNOME, Compositor.CINNAMON, Compositor.KDE, Compositor.SWAY,
                       Compositor.HYPRLAND)])
    def test_the_others_leave_the_pointer_alone(self, compositor):
        assert isinstance(backend_for(compositor).pointer_hiding(), UncontrolledPointer)


class FakeSway:
    def __init__(self, config=""):
        self.commands = []
        self._config = config

    def command(self, command):
        self.commands.append(command)

    def config(self):
        return self._config


def _files(**contents):
    return lambda path: contents.get(path, "")


class TestUsersHideCursor:
    def test_reads_seat_settings_in_config_order(self):
        config = "seat * hide_cursor 3000\nseat seat0 hide_cursor 500\n"
        assert users_hide_cursor(config) == [("*", "3000"), ("seat0", "500")]

    def test_skips_the_when_typing_switch(self):
        assert users_hide_cursor("seat * hide_cursor when-typing enable\n") == []

    @pytest.mark.skipif(sys.platform == "win32", reason="Sway config paths")
    def test_follows_includes_where_they_stand(self, tmp_path):
        (tmp_path / "10-cursor.conf").write_text("x")
        (tmp_path / "20-other.conf").write_text("x")
        config = f"seat * hide_cursor 100\ninclude {tmp_path}/*\nseat seat0 hide_cursor 200\n"
        read = _files(**{f"{tmp_path}/10-cursor.conf": "seat * hide_cursor 4000",
                         f"{tmp_path}/20-other.conf": "bar { }"})
        assert users_hide_cursor(config, read) == [
            ("*", "100"), ("*", "4000"), ("seat0", "200")]

    def test_an_include_of_itself_ends(self, tmp_path):
        loop = tmp_path / "loop.conf"
        loop.write_text("x")
        read = _files(**{str(loop): f"seat * hide_cursor 7\ninclude {loop}"})
        assert users_hide_cursor(f"include {loop}", read) == [("*", "7")]


class TestSwayPointerHiding:
    def test_starting_hands_the_pointer_back_to_the_users_config(self):
        sway = FakeSway("seat seat0 hide_cursor 2500")
        SwayPointerHiding(sway)
        assert sway.commands == ["seat * hide_cursor 0", "seat seat0 hide_cursor 2500"]

    def test_hides_the_idle_pointer_after_a_second(self):
        sway = FakeSway()
        hiding = SwayPointerHiding(sway)
        sway.commands.clear()
        hiding.hide_while_idle()
        hiding.hide_while_idle()
        assert sway.commands == ["seat * hide_cursor 1000"]

    def test_keeping_it_visible_restores_the_users_setting(self):
        sway = FakeSway("seat * hide_cursor 5000")
        hiding = SwayPointerHiding(sway)
        hiding.hide_while_idle()
        sway.commands.clear()
        hiding.keep_visible()
        hiding.keep_visible()
        assert sway.commands == ["seat * hide_cursor 0", "seat * hide_cursor 5000"]


class FakeHyprlandCursor:
    def __init__(self, timeout=0.0):
        self.timeout = timeout
        self.set_to = []

    def inactive_timeout(self):
        return self.timeout

    def set_inactive_timeout(self, seconds):
        self.set_to.append(seconds)
        self.timeout = float(seconds)


class TestHyprlandPointerHiding:
    def test_hides_the_idle_pointer_after_a_second_and_gives_it_back(self, tmp_path):
        cursor, marker = FakeHyprlandCursor(), tmp_path / "marker"
        hiding = HyprlandPointerHiding(cursor, marker)
        hiding.hide_while_idle()
        hiding.hide_while_idle()
        assert cursor.set_to == [1] and marker.exists()
        hiding.keep_visible()
        hiding.keep_visible()
        assert cursor.set_to == [1, 0] and not marker.exists()

    def test_a_timeout_of_the_users_own_is_left_alone(self, tmp_path):
        cursor, marker = FakeHyprlandCursor(timeout=5.0), tmp_path / "marker"
        hiding = HyprlandPointerHiding(cursor, marker)
        hiding.hide_while_idle()
        hiding.keep_visible()
        assert cursor.set_to == [] and not marker.exists()

    def test_starting_after_a_crash_gives_the_pointer_back(self, tmp_path):
        cursor, marker = FakeHyprlandCursor(timeout=1.0), tmp_path / "marker"
        marker.touch()
        HyprlandPointerHiding(cursor, marker)
        assert cursor.set_to == [0] and not marker.exists()

    def test_starting_without_a_crash_touches_nothing(self, tmp_path):
        cursor = FakeHyprlandCursor()
        HyprlandPointerHiding(cursor, tmp_path / "marker")
        assert cursor.set_to == []
