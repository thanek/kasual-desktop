"""Hands the pad to the bundled app in front over the session bus, and takes the hints it wants shown."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Iterable

from PyQt6.QtCore import QObject, QTimer, pyqtClassInfo, pyqtSlot
from PyQt6.QtDBus import QDBusConnection, QDBusMessage

from domain.catalog.window_rules import walk_parent_chain
from domain.input.frame_batcher import FrameBatcher
from domain.input.gamepad_events import GamepadConnected
from domain.shared.event_emitter import Unsubscribe
from kasual_kit.hints import Hints
from kasual_kit.kasual_bus import (
    APPS_INTERFACE, APPS_PATH, PAD_CHANGED_SIGNAL, PAD_FRAME_SIGNAL, PAD_HOLDER_SIGNAL, SERVICE,
)
from kasual_kit.pad_controls import PadFamily
from kasual_kit.pad_frame import PadFrame

logger = logging.getLogger(__name__)

PROTOCOL_VERSION = 1

_BUS_DAEMON = "org.freedesktop.DBus"
_BUS_DAEMON_PATH = "/org/freedesktop/DBus"
_NAME_OWNER_CHANGED = "NameOwnerChanged"


class _Departures(QObject):
    def __init__(self, bus: QDBusConnection, on_gone: Callable[[str], None], parent: QObject) -> None:
        super().__init__(parent)
        self._on_gone = on_gone
        bus.connect(_BUS_DAEMON, _BUS_DAEMON_PATH, _BUS_DAEMON, _NAME_OWNER_CHANGED, self._owner_changed)

    @pyqtSlot(str, str, str)
    def _owner_changed(self, name: str, _old_owner: str, new_owner: str) -> None:
        if not new_owner:
            self._on_gone(name)


@pyqtClassInfo("D-Bus Interface", APPS_INTERFACE)
class AppsChannel(QObject):
    def __init__(
        self,
        on_app_frame: Callable[[Callable[[PadFrame], None]], Unsubscribe],
        on_pad_connected: Callable[[Callable[[GamepadConnected], None]], Unsubscribe],
        on_pad_holder_changed: Callable[[Callable[[bool], None]], Unsubscribe],
        foreground_pid: Callable[[], int | None],
        tile_pids: Callable[[], Iterable[int]],
        parent_of: Callable[[int], int | None],
        parent: QObject | None = None,
        now: Callable[[], float] = time.monotonic,
        on_hints_changed: Callable[[], None] = lambda: None,
        on_keys_used: Callable[[], None] = lambda: None,
    ) -> None:
        super().__init__(parent)
        self._on_hints_changed = on_hints_changed
        self._on_keys_used = on_keys_used
        self._foreground_pid = foreground_pid
        self._tile_pids = tile_pids
        self._parent_of = parent_of
        self._now = now
        self._bus = QDBusConnection.sessionBus()
        self._attached: dict[str, int | None] = {}
        self._hints: dict[str, tuple[int | None, Hints]] = {}
        self._departures = _Departures(self._bus, self._forget_hints_of, parent=self)
        self._family = PadFamily.XBOX
        self._batcher = FrameBatcher()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._send_due_motion)
        self._unsubscriptions = [
            on_app_frame(self._queue),
            on_pad_connected(self._announce_pad),
            on_pad_holder_changed(self._announce_the_pad_holder),
        ]
        self._publish()

    def _publish(self) -> None:
        published = (
            self._bus.registerObject(APPS_PATH, self, QDBusConnection.RegisterOption.ExportAllSlots)
            and self._bus.registerService(SERVICE)
        )
        if published:
            logger.info("Apps channel published (%s %s)", SERVICE, APPS_PATH)
        else:
            logger.warning("Apps channel unavailable: %s", self._bus.lastError().message())

    @pyqtSlot(str, QDBusMessage, result=str)
    def Attach(self, app_id: str, message: QDBusMessage) -> str:
        sender = message.service()
        pid = self._bus.interface().servicePid(sender).value()
        tile_pid = self._tile_of(pid)
        self._attached[sender] = tile_pid
        logger.info("App %s attached as %s (pid %s, tile pid %s)", app_id, sender, pid, tile_pid)
        return json.dumps({
            "version": PROTOCOL_VERSION,
            "pad_family": self._family.value,
            "feeds_pad": tile_pid is not None,
        })

    @pyqtSlot(str, QDBusMessage)
    def ShowHints(self, hints_json: str, message: QDBusMessage) -> None:
        sender = message.service()
        try:
            hints = Hints.from_json(hints_json)
        except (ValueError, KeyError, TypeError, AttributeError):
            logger.warning("Hints from %s are not readable: %s", sender, hints_json)
            return
        self._hints[sender] = (self._tile_of_sender(sender), hints)
        self._on_hints_changed()

    @pyqtSlot(QDBusMessage)
    def HideHints(self, message: QDBusMessage) -> None:
        self._forget_hints_of(message.service())

    @pyqtSlot(QDBusMessage)
    def KeysUsed(self, message: QDBusMessage) -> None:
        if self._tile_of_sender(message.service()) == self._foreground_pid():
            self._on_keys_used()

    def hints_in_front(self) -> Hints | None:
        in_front = self._foreground_pid()
        if in_front is None:
            return None
        return next((hints for tile_pid, hints in self._hints.values() if tile_pid == in_front), None)

    def _forget_hints_of(self, sender: str) -> None:
        if self._hints.pop(sender, None) is not None:
            self._on_hints_changed()

    def _tile_of_sender(self, sender: str) -> int | None:
        tile_pid = self._attached.get(sender)
        if tile_pid is None:
            tile_pid = self._tile_of(self._bus.interface().servicePid(sender).value())
        return tile_pid

    def _tile_of(self, pid: int) -> int | None:
        tiles = set(self._tile_pids())
        return next((ancestor for ancestor in walk_parent_chain(pid, self._parent_of) if ancestor in tiles), None)

    def _announce_pad(self, connected: GamepadConnected) -> None:
        self._family = connected.family
        self._broadcast(PAD_CHANGED_SIGNAL, {"pad_family": self._family.value})

    def _announce_the_pad_holder(self, kasual_desktop_holds_it: bool) -> None:
        self._broadcast(PAD_HOLDER_SIGNAL, {"kasual_desktop_holds_it": kasual_desktop_holds_it})

    def _broadcast(self, signal: str, payload: dict) -> None:
        message = QDBusMessage.createSignal(APPS_PATH, APPS_INTERFACE, signal)
        message.setArguments([json.dumps(payload)])
        self._bus.send(message)

    def _queue(self, frame: PadFrame) -> None:
        ready = self._batcher.add(frame, self._now())
        if ready is not None:
            self._send(ready)
            return
        due_in = self._batcher.due_in(self._now())
        if due_in is not None and not self._timer.isActive():
            self._timer.start(max(1, round(due_in * 1000)))

    def _send_due_motion(self) -> None:
        ready = self._batcher.take(self._now())
        if ready is not None:
            self._send(ready)

    def _send(self, frame: PadFrame) -> None:
        in_front = self._foreground_pid()
        if in_front is None:
            return
        for target, tile_pid in self._attached.items():
            if tile_pid == in_front:
                message = QDBusMessage.createTargetedSignal(target, APPS_PATH, APPS_INTERFACE, PAD_FRAME_SIGNAL)
                message.setArguments([frame.to_json()])
                self._bus.send(message)
