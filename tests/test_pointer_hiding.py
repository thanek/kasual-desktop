from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtDBus import QDBusMessage

from domain.input.gamepad_events import GamepadConnected, GamepadDisconnected
from domain.input.pointer_hiding import UncontrolledPointer
from domain.shared.event_emitter import EventEmitter
from infrastructure.gnome.input import pointer_hiding as gnome_pointer
from infrastructure.gnome.input.pointer_hiding import (
    NAME_OWNED_WHILE_THE_IDLE_POINTER_HIDES, GnomePointerHiding,
)
from infrastructure.kde.input import pointer_hiding as kde_pointer
from infrastructure.kde.input.pointer_hiding import (
    EFFECT_GROUP, ENABLED_BY_USER, HIDE_CURSOR_EFFECT, IDLE_SECONDS, INACTIVITY_DURATION,
    PLUGINS_GROUP, SET_BY_KASUAL_DESKTOP, KwinPointerHiding,
)
from infrastructure.linux.compositor import Compositor, build_pointer_hiding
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


class TestGnomePointerHiding:
    def test_hiding_is_asked_for_by_owning_the_name(self):
        with patch.object(gnome_pointer.QDBusConnection, "sessionBus") as bus:
            GnomePointerHiding().hide_while_idle()
            GnomePointerHiding().keep_visible()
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
    def test_gnome_hides_through_the_extension(self):
        assert isinstance(build_pointer_hiding(Compositor.GNOME), GnomePointerHiding)

    def test_kde_hides_through_kwin(self):
        with patch.object(kde_pointer, "_kwin_effects"), \
                patch.object(kde_pointer, "KconfigKwinRc", return_value=FakeKwinRc()):
            assert isinstance(build_pointer_hiding(Compositor.KDE), KwinPointerHiding)

    @pytest.mark.parametrize(
        "compositor",
        [c for c in Compositor if c not in (Compositor.GNOME, Compositor.KDE)])
    def test_the_others_leave_the_pointer_alone(self, compositor):
        assert isinstance(build_pointer_hiding(compositor), UncontrolledPointer)
