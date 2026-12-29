"""Shared `GamepadSignals` / `PadControl` plumbing for platform gamepad watchers.

Both platform watchers read a physical pad on a background thread yet must touch
their observers only on the GUI thread. That bridge (the `_hop_*` pyqtSignals,
the `EventEmitter` trio, the LIFO handler stack) lives here; a subclass need
only drive its device read loop and call the protected `_hop_*` methods.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from domain.input.focus_stack import InputFocusStack
from domain.input.gamepad_events import (
    BtnModePressed, GamepadConnected, GamepadDisconnected,
)
from domain.input.gamepad_signals import GamepadSignals
from domain.input.pad_control import PadControl
from domain.input.recall import RecallChords
from domain.input.recall_buttons import RECALL_BUTTON_OF, DpadDirections, RecallButton
from domain.input.recall_shortcut import RecallShortcut, UnsavedRecallShortcut
from domain.input.vocabulary import GlobalTrigger, Shortcut, TileTrigger
from domain.shared.event_emitter import EventEmitter, Unsubscribe
from kasual_kit.pad_controls import PadFamily
from kasual_kit.pad_frame import PadFrame
from infrastructure.common.qt._meta import ProtocolQtMeta

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _Listener:
    handler: Callable[[str], None]
    on_held: Callable[[frozenset[RecallButton]], None]


class BaseGamepadWatcher(
    QObject, PadControl, GamepadSignals, metaclass=ProtocolQtMeta
):
    """Owns the GUI-thread bridge and the two domain ports; subclasses add the loop.

    Everything the `_hop_*` methods touch (handler stack, emitters, the
    `_connected` latch) is only ever read or written on the GUI thread, so
    subclasses never need to synchronise against observers themselves.
    """

    _nav_hop          = pyqtSignal(str)
    _btn_mode_hop     = pyqtSignal()
    _pad_btn_mode_hop = pyqtSignal()
    _heard_hop        = pyqtSignal(object, bool)
    _connected_hop    = pyqtSignal(object)
    _disconnected_hop = pyqtSignal()

    def __init__(self, recall_shortcut: RecallShortcut | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._recall_shortcut = recall_shortcut or RecallShortcut(UnsavedRecallShortcut())
        self._app_trigger: TileTrigger = GlobalTrigger.NOT_CHOSEN
        self._stack = InputFocusStack()   # who receives navigation events (LIFO)
        self._connected = False   # replayed to late subscribers, see on_connected
        self._family = PadFamily.XBOX
        self._chords = RecallChords(on_recall=self._hop_btn_mode)
        self._dpad = DpadDirections()
        self._listener: _Listener | None = None
        self._heard: frozenset[RecallButton] = frozenset()

        self._btn_mode_emitter     = EventEmitter[BtnModePressed]()
        self._connected_emitter    = EventEmitter[GamepadConnected]()
        self._disconnected_emitter = EventEmitter[GamepadDisconnected]()
        self._activity_emitter     = EventEmitter[None]()
        self._pad_used_emitter     = EventEmitter[None]()
        self._pad_holder_emitter   = EventEmitter[bool]()
        self._kasual_desktop_holds_the_pad = False
        self._shortcut_emitter = EventEmitter[Shortcut]()
        self._announced_shortcut = self._trigger_in_effect()
        self._recall_shortcut.on_changed(self._announce_the_shortcut)

        # Bound-method slots (not lambdas) so each fan-out runs on the GUI thread
        # and is individually testable.
        self._nav_hop.connect(self._on_pad_nav_hop)
        self._btn_mode_hop.connect(self._on_btn_mode_hop)
        self._pad_btn_mode_hop.connect(self._on_pad_btn_mode_hop)
        self._heard_hop.connect(self._on_heard_hop)
        self._connected_hop.connect(self._on_connected_hop)
        self._disconnected_hop.connect(self._on_disconnected_hop)

    # ── Protected hops (call from the background loop) ────────────────────────

    def _hop_nav(self, event: str) -> None:
        self._nav_hop.emit(event)

    def _hop_btn_mode(self) -> None:
        self._pad_btn_mode_hop.emit()

    def _hop_connected(self, family: PadFamily = PadFamily.XBOX) -> None:
        self._connected_hop.emit(family)

    def _hop_disconnected(self) -> None:
        self._disconnected_hop.emit()

    def _is_listened_to(self) -> bool:
        listener = self._listener
        return listener is not None and self._stack.top() == listener.handler

    def _hop_heard(self, button: RecallButton, down: bool) -> None:
        self._heard_hop.emit(button, down)

    def _hop_heard_in(self, frame: PadFrame) -> None:
        for buttons, down in ((frame.pressed, True), (frame.released, False)):
            for button in buttons:
                if button in RECALL_BUTTON_OF:
                    self._hop_heard(RECALL_BUTTON_OF[button], down)
        for direction, down in self._dpad.changes(frame.analogs):
            self._hop_heard(direction, down)

    def _watch_the_dpad_for_chords(self, frame: PadFrame) -> None:
        kasual_active = self._stack.suppressed
        for direction, down in self._dpad.changes(frame.analogs):
            if down:
                self._chords.press(direction, kasual_active=kasual_active, trigger=self._trigger_in_effect())
            else:
                self._chords.release(direction, suppressed=kasual_active)

    def _forget_what_is_held(self) -> None:
        self._chords.cancel()
        self._dpad.forget()

    # ── GUI-thread slots ──────────────────────────────────────────────────────

    def _dispatch(self, event: str) -> None:
        """Deliver a navigation event to the active handler (on the GUI thread)."""
        self._activity_emitter.emit(None)
        self._stack.dispatch(event)

    def _on_pad_nav_hop(self, event: str) -> None:
        self._pad_used_emitter.emit(None)
        self._dispatch(event)

    def _on_pad_btn_mode_hop(self) -> None:
        self._pad_used_emitter.emit(None)
        self._on_btn_mode_hop()

    def _on_btn_mode_hop(self) -> None:
        self._activity_emitter.emit(None)
        self._btn_mode_emitter.emit(BtnModePressed())

    def _on_heard_hop(self, button: RecallButton, down: bool) -> None:
        if not self._is_listened_to():
            return
        self._pad_used_emitter.emit(None)
        self._activity_emitter.emit(None)
        self._hear(self._heard | {button} if down else self._heard - {button})

    def _hear(self, held: frozenset[RecallButton]) -> None:
        if held != self._heard:
            self._heard = held
            self._listener.on_held(held)

    def _on_connected_hop(self, family: PadFamily = PadFamily.XBOX) -> None:
        self._connected = True
        self._family = family
        self._recall_shortcut.name_buttons_as_on(family)
        self._activity_emitter.emit(None)
        self._connected_emitter.emit(GamepadConnected(family))

    def _on_disconnected_hop(self) -> None:
        self._connected = False
        if self._is_listened_to():
            self._hear(frozenset())
        self._disconnected_emitter.emit(GamepadDisconnected())

    # ── GamepadSignals port ────────────────────────────────────────────────────

    def on_btn_mode(self, handler: Callable[[], None]) -> Unsubscribe:
        return self._btn_mode_emitter.subscribe(lambda _evt: handler())

    def on_activity(self, handler: Callable[[], None]) -> Unsubscribe:
        return self._activity_emitter.subscribe(lambda _evt: handler())

    def on_pad_used(self, handler: Callable[[], None]) -> Unsubscribe:
        return self._pad_used_emitter.subscribe(lambda _evt: handler())

    def on_connected(
        self, handler: Callable[[GamepadConnected], None]
    ) -> Unsubscribe:
        unsubscribe = self._connected_emitter.subscribe(handler)
        # A late subscriber missed the one-shot connected hop; replay it now.
        if self._connected:
            QTimer.singleShot(0, lambda: handler(GamepadConnected(self._family)))
        return unsubscribe

    def on_disconnected(
        self, handler: Callable[[GamepadDisconnected], None]
    ) -> Unsubscribe:
        return self._disconnected_emitter.subscribe(handler)

    # ── PadControl port ────────────────────────────────────────────────────────

    def set_app_btn_mode_trigger(self, trigger: TileTrigger) -> None:
        self._app_trigger = trigger
        self._announce_the_shortcut()

    def shortcut_in_effect(self) -> Shortcut:
        return self._announced_shortcut

    def on_shortcut_in_effect(self, handler: Callable[[Shortcut], None]) -> Unsubscribe:
        unsubscribe = self._shortcut_emitter.subscribe(handler)
        handler(self._announced_shortcut)
        return unsubscribe

    def _announce_the_shortcut(self) -> None:
        in_effect = self._trigger_in_effect()
        if in_effect != self._announced_shortcut:
            self._announced_shortcut = in_effect
            self._shortcut_emitter.emit(in_effect)

    def _trigger_in_effect(self) -> Shortcut:
        return self._recall_shortcut.over(self._app_trigger)

    def hear_held_buttons(self, while_on_top: Callable[[str], None],
                          on_held: Callable[[frozenset[RecallButton]], None]) -> Unsubscribe:
        listener = self._listener = _Listener(while_on_top, on_held)
        self._heard = frozenset()
        self._forget_what_is_held()

        def stop() -> None:
            if self._listener is listener:
                self._listener = None
        return stop

    def push_handler(self, handler: Callable[[str], None]) -> None:
        self._stack.push(handler)
        self._announce_the_pad_holder()

    def push_handler_beneath(self, handler: Callable[[str], None]) -> None:
        self._stack.push_beneath(handler)
        self._announce_the_pad_holder()

    def pop_handler(self, handler: Callable[[str], None]) -> None:
        self._stack.pop(handler)
        self._announce_the_pad_holder()

    def on_pad_holder_changed(self, handler: Callable[[bool], None]) -> Unsubscribe:
        return self._pad_holder_emitter.subscribe(handler)

    def _announce_the_pad_holder(self) -> None:
        holds_it = self._stack.suppressed
        if holds_it != self._kasual_desktop_holds_the_pad:
            self._kasual_desktop_holds_the_pad = holds_it
            self._pad_holder_emitter.emit(holds_it)

    def inject(self, event: str) -> None:
        """Inject a navigation event (e.g. from keyboard) into the active handler."""
        self._dispatch(event)

    def top_handler(self) -> Callable[[str], None] | None:
        """The handler currently receiving events, or None if the stack is empty."""
        return self._stack.top()

    def is_connected(self) -> bool:
        return self._connected

    def trigger_btn_mode(self) -> None:
        """Request BTN_MODE from outside the gamepad (e.g. a keyboard shortcut).

        Routed through the same GUI-thread hop as a real press, so observers run
        on the GUI thread regardless of the caller."""
        self._btn_mode_hop.emit()

    def trigger_home(self) -> None:
        """Open the Home overlay (keyboard equivalent of BTN_MODE)."""
        self.trigger_btn_mode()
