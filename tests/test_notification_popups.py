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
from infrastructure.kde.notifications import popups as plasma_popups
from infrastructure.kde.notifications.popups import OpenPopups, PlasmaNotificationPopups
from infrastructure.linux.compositor import Compositor, build_notification_popups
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
        with patch.object(helper.QDBusConnection, "sessionBus") as bus:
            GnomeNotificationPopups().dismiss_all()
        message = bus.return_value.asyncCall.call_args.args[0]
        assert message.service() == helper.SERVICE
        assert message.member() == "DismissBanners"


def _notify_call(sender, serial):
    return (f"method call time=1.0 sender={sender} -> destination=:1.19 serial={serial} "
            "path=/org/freedesktop/Notifications; interface=org.freedesktop.Notifications; "
            "member=Notify")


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


class TestPlasmaOpenPopups:
    def test_the_id_plasma_answers_a_notify_with_is_open(self):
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


class TestPlasmaPopups:
    def test_plasma_expires_ordinary_popups_without_being_asked(self):
        with patch.object(plasma_popups.QDBusConnection, "sessionBus") as bus:
            PlasmaNotificationPopups().expire_without_keyboard_or_mouse()
            PlasmaNotificationPopups().wait_for_keyboard_or_mouse()
        bus.assert_not_called()

    def test_dismissal_closes_every_open_popup_without_blocking(self):
        open_popups = OpenPopups()
        _read(open_popups, _notify_call(":1.5", 9), _reply(":1.5", 9), "   uint32 17",
              _notify_call(":1.5", 10), _reply(":1.5", 10), "   uint32 18")
        with patch.object(plasma_popups.QDBusConnection, "sessionBus") as bus:
            PlasmaNotificationPopups(open_popups).dismiss_all()
        messages = [c.args[0] for c in bus.return_value.asyncCall.call_args_list]
        assert [(m.service(), m.member()) for m in messages] == [
            (plasma_popups.SERVICE, "CloseNotification")] * 2
        assert [m.arguments() for m in messages] == [[17], [18]]


class TestBuilder:
    def test_gnome_controls_its_popups(self):
        assert isinstance(
            build_notification_popups(Compositor.GNOME), GnomeNotificationPopups)

    def test_plasma_controls_its_popups(self):
        assert isinstance(
            build_notification_popups(Compositor.KDE), PlasmaNotificationPopups)

    @pytest.mark.parametrize(
        "compositor", [c for c in Compositor if c not in (Compositor.GNOME, Compositor.KDE)])
    def test_the_others_do_not_yet(self, compositor):
        assert isinstance(build_notification_popups(compositor), UncontrolledPopups)
