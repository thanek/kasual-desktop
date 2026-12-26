"""Tests for the popups adapters and their gamepad wiring."""

from unittest.mock import patch

import pytest

from domain.input.gamepad_events import GamepadConnected, GamepadDisconnected
from domain.notifications.popups import UncontrolledPopups
from domain.shared.event_emitter import EventEmitter
from infrastructure.gnome import helper
from infrastructure.gnome.notifications import popups as gnome_popups
from infrastructure.gnome.notifications.popups import (
    NAME_OWNED_WHILE_A_GAMEPAD_DRIVES, GnomeNotificationPopups,
)
from infrastructure.linux.backend import backend_for
from infrastructure.linux.compositor import Compositor
from infrastructure.linux.notifications import popups as freedesktop_popups
from infrastructure.linux.notifications.popups import FreedesktopNotificationPopups, OpenPopups
from session import expire_popups_while_a_gamepad_drives


class FakeGamepad:
    def __init__(self):
        self.connected = EventEmitter()
        self.disconnected = EventEmitter()
        self.on_connected = self.connected.subscribe
        self.on_disconnected = self.disconnected.subscribe


class RecordingPopups(UncontrolledPopups):
    def __init__(self):
        self.calls = []

    def expire_without_keyboard_or_mouse(self):
        self.calls.append("expire")

    def wait_for_keyboard_or_mouse(self):
        self.calls.append("wait")


class TestGamepadWiring:
    def test_popups_expire_only_while_the_gamepad_is_connected(self):
        gamepad, popups = FakeGamepad(), RecordingPopups()
        expire_popups_while_a_gamepad_drives(gamepad, popups)
        assert popups.calls == []
        gamepad.connected.emit(GamepadConnected())
        gamepad.disconnected.emit(GamepadDisconnected())
        assert popups.calls == ["expire", "wait"]


class TestGnomePopups:
    def test_gamepad_is_announced_by_owning_the_name(self):
        with patch.object(gnome_popups.QDBusConnection, "sessionBus") as bus:
            GnomeNotificationPopups().expire_without_keyboard_or_mouse()
            GnomeNotificationPopups().wait_for_keyboard_or_mouse()
        bus.return_value.registerService.assert_called_once_with(
            NAME_OWNED_WHILE_A_GAMEPAD_DRIVES)
        bus.return_value.unregisterService.assert_called_once_with(
            NAME_OWNED_WHILE_A_GAMEPAD_DRIVES)

    def test_dismissal_goes_to_the_helper_without_blocking(self):
        with patch("infrastructure.linux.shell_extension.QDBusConnection.sessionBus") as bus:
            GnomeNotificationPopups().dismiss_all()
        message = bus.return_value.asyncCall.call_args.args[0]
        assert message.service() == helper.SERVICE
        assert message.member() == "DismissBanners"


def _notify_call(sender, serial):
    return (f"method call time=1.0 sender={sender} -> destination=:1.19 serial={serial} "
            "path=/org/freedesktop/Notifications; interface=org.freedesktop.Notifications; "
            "member=Notify")


def _urgency(level):
    return ["   array [", "      dict entry(", '         string "urgency"',
            f"         variant             byte {level}", "      )", "   ]"]


def _reply(destination, reply_serial, kind="method return"):
    return f"{kind} time=1.1 sender=:1.19 -> destination={destination} serial=900 reply_serial={reply_serial}"


def _closed():
    return ("signal time=1.2 sender=:1.19 -> destination=(null destination) serial=901 "
            "path=/org/freedesktop/Notifications; interface=org.freedesktop.Notifications; "
            "member=NotificationClosed")


def _read(open_popups, *lines):
    for line in lines:
        open_popups.read(line)
    return open_popups.ids()


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class TestOpenPopups:
    def test_the_id_the_daemon_answers_a_notify_with_is_open(self):
        assert _read(OpenPopups(),
                     _notify_call(":1.5", 9), '   string "Kasual"', "   uint32 0",
                     _reply(":1.5", 9), "   uint32 17") == [17]

    def test_a_closed_notification_is_no_longer_open(self):
        assert _read(OpenPopups(),
                     _notify_call(":1.5", 9), _reply(":1.5", 9), "   uint32 17",
                     _closed(), "   uint32 17", "   uint32 1") == []

    def test_the_close_reason_is_not_taken_for_an_id(self):
        assert _read(OpenPopups(),
                     _notify_call(":1.5", 9), _reply(":1.5", 9), "   uint32 1",
                     _closed(), "   uint32 7", "   uint32 1") == [1]

    def test_replies_to_other_calls_open_nothing(self):
        assert _read(OpenPopups(),
                     _notify_call(":1.5", 9), _reply(":1.5", 8), "   uint32 3",
                     _reply(":1.6", 9), "   uint32 4") == []

    def test_a_refused_notify_opens_nothing(self):
        assert _read(OpenPopups(),
                     _notify_call(":1.5", 9), _reply(":1.5", 9, kind="error"),
                     '   string "refused"', _reply(":1.5", 9), "   uint32 5") == []


class TestOrdinaryPopupsOpenFor:
    def _open(self, clock, serial, notification_id, *hints):
        open_popups = OpenPopups(clock)
        _read(open_popups, _notify_call(":1.5", serial), *hints,
              _reply(":1.5", serial), f"   uint32 {notification_id}")
        return open_popups

    def test_an_ordinary_popup_is_due_once_open_long_enough(self):
        clock = Clock()
        open_popups = self._open(clock, 9, 17, *_urgency(1))
        clock.now += 4.9
        assert open_popups.ordinary_open_for(5.0) == []
        clock.now += 0.1
        assert open_popups.ordinary_open_for(5.0) == [17]

    def test_a_popup_without_an_urgency_hint_is_ordinary(self):
        clock = Clock()
        open_popups = self._open(clock, 9, 17)
        clock.now += 5.0
        assert open_popups.ordinary_open_for(5.0) == [17]

    def test_a_critical_popup_is_never_due(self):
        clock = Clock()
        open_popups = self._open(clock, 9, 17, *_urgency(2))
        clock.now += 60.0
        assert open_popups.ordinary_open_for(5.0) == []
        assert open_popups.ids() == [17]

    def test_a_body_that_reads_urgency_marks_nothing_critical(self):
        clock = Clock()
        open_popups = self._open(clock, 9, 17, '   string "urgency"', '   string "body"')
        clock.now += 5.0
        assert open_popups.ordinary_open_for(5.0) == [17]

    def test_a_replacing_notify_restarts_the_clock(self):
        clock = Clock()
        open_popups = self._open(clock, 9, 17)
        clock.now += 4.0
        _read(open_popups, _notify_call(":1.5", 10), "   uint32 17",
              _reply(":1.5", 10), "   uint32 17")
        clock.now += 4.0
        assert open_popups.ordinary_open_for(5.0) == []


def _closed_ids(bus):
    messages = [c.args[0] for c in bus.return_value.asyncCall.call_args_list]
    assert {(m.service(), m.member()) for m in messages} <= {
        (freedesktop_popups.SERVICE, "CloseNotification")}
    return [m.arguments()[0] for m in messages]


class TestFreedesktopPopups:
    def test_a_daemon_that_expires_its_own_popups_is_left_to_it(self, qapp):
        popups = FreedesktopNotificationPopups()
        popups.expire_without_keyboard_or_mouse()
        assert not popups._expiry.isActive()

    def test_ordinary_popups_are_closed_only_while_a_gamepad_drives(self, qapp):
        popups = FreedesktopNotificationPopups(closes_ordinary_after_s=5.0)
        popups.expire_without_keyboard_or_mouse()
        assert popups._expiry.isActive()
        popups.wait_for_keyboard_or_mouse()
        assert not popups._expiry.isActive()

    def test_expiry_closes_the_ordinary_popups_that_are_due(self, qapp):
        clock = Clock()
        open_popups = OpenPopups(clock)
        _read(open_popups, _notify_call(":1.5", 9), _reply(":1.5", 9), "   uint32 17",
              _notify_call(":1.5", 10), *_urgency(2), _reply(":1.5", 10), "   uint32 18")
        clock.now += 5.0
        with patch.object(freedesktop_popups.QDBusConnection, "sessionBus") as bus:
            FreedesktopNotificationPopups(open_popups, closes_ordinary_after_s=5.0)._close_expired()
        assert _closed_ids(bus) == [17]

    def test_dismissal_closes_every_open_popup_without_blocking(self, qapp):
        open_popups = OpenPopups()
        _read(open_popups, _notify_call(":1.5", 9), _reply(":1.5", 9), "   uint32 17",
              _notify_call(":1.5", 10), *_urgency(2), _reply(":1.5", 10), "   uint32 18")
        with patch.object(freedesktop_popups.QDBusConnection, "sessionBus") as bus:
            FreedesktopNotificationPopups(open_popups).dismiss_all()
        assert _closed_ids(bus) == [17, 18]


class TestBuilder:
    def test_gnome_controls_its_popups(self):
        assert isinstance(
            backend_for(Compositor.GNOME).notification_popups(), GnomeNotificationPopups)

    def test_plasma_popups_are_closed_over_freedesktop_and_expire_by_themselves(self, qapp):
        popups = backend_for(Compositor.KDE).notification_popups()
        assert isinstance(popups, FreedesktopNotificationPopups)
        assert popups._closes_ordinary_after_s is None

    @pytest.mark.parametrize("compositor", [
        Compositor.SWAY, Compositor.HYPRLAND, Compositor.LABWC, Compositor.WAYFIRE])
    def test_wlroots_daemons_get_their_ordinary_popups_closed(self, qapp, compositor):
        popups = backend_for(compositor).notification_popups()
        assert isinstance(popups, FreedesktopNotificationPopups)
        assert popups._closes_ordinary_after_s == 5.0

    @pytest.mark.parametrize("compositor", [Compositor.COSMIC, Compositor.UNKNOWN])
    def test_the_others_do_not_yet(self, compositor):
        assert isinstance(backend_for(compositor).notification_popups(), UncontrolledPopups)
