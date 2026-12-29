import logging
import select
import threading
import time

from collections.abc import Callable
from functools import partial

from PyQt6.QtCore import QObject, pyqtSignal
from evdev import InputDevice, InputEvent, ecodes, list_devices

from domain.shared.event_emitter import EventEmitter, Unsubscribe
from kasual_kit.pad_frame import PadFrame, feed
from kasual_kit.pad_interpreter import PadInterpreter
from domain.input.recall import Forwarding, RecallTrigger
from domain.input.recall_buttons import RECALL_BUTTON_OF, RecallButton
from domain.input.recall_shortcut import RecallShortcut
from domain.input.vocabulary import HOME_ALONE
from infrastructure.common.input.gamepad_watcher_base import BaseGamepadWatcher
from infrastructure.linux.input.pad_layout import DPAD_KEYS, NO_PAD, PadLayout, read_pad_layout
from infrastructure.linux.input.virtual_pad import VIRTUAL_DEVICE_NAME, VirtualPad

logger = logging.getLogger(__name__)

VALVE_VENDOR_ID                  = 0x28DE
STEAM_VIRTUAL_GAMEPAD_PRODUCT_ID = 0x11FF


def is_steam_virtual_gamepad(device: InputDevice) -> bool:
    return (device.info.vendor, device.info.product) == (VALVE_VENDOR_ID, STEAM_VIRTUAL_GAMEPAD_PRODUCT_ID)


def grabbable_layout(device: InputDevice) -> PadLayout | None:
    if device.name == VIRTUAL_DEVICE_NAME or is_steam_virtual_gamepad(device):
        return None
    return read_pad_layout(device)


class GamepadWatcher(BaseGamepadWatcher):
    """Reads events from a physical gamepad (evdev) in a background thread.

    The shared `PadControl` / `GamepadSignals` plumbing lives in
    :class:`BaseGamepadWatcher`; this adapter adds the Linux device handling.

    The gamepad is always grabbed exclusively. Its events are forwarded to a virtual
    gamepad (UInput, name: VIRTUAL_DEVICE_NAME), which external applications (e.g.
    Steam) consume, except for the buttons that recall the Home menu.
    """

    _app_frame_hop = pyqtSignal(object)

    def __init__(self, recall_shortcut: RecallShortcut | None = None, parent: QObject | None = None):
        super().__init__(recall_shortcut, parent)
        self._app_frame_emitter = EventEmitter[PadFrame]()
        self._app_frame_hop.connect(self._on_app_frame_hop)
        self._frame = PadFrame()
        self._home = RecallTrigger(HOME_ALONE, on_recall=self._hop_btn_mode)
        self._interpreter = PadInterpreter(on_event=self._hop_nav)

        self._lock = threading.Lock()
        self._device: InputDevice | None              = None
        self._refresh_requested: bool                 = False
        self._layout: PadLayout                       = NO_PAD

        threading.Thread(target=self._loop, daemon=True, name="gamepad-watcher").start()

    # ── PadControl extras (Linux-specific) ─────────────────────────────────────

    def on_app_frame(self, handler: Callable[[PadFrame], None]) -> Unsubscribe:
        return self._app_frame_emitter.subscribe(handler)

    def _on_app_frame_hop(self, frame: PadFrame) -> None:
        self._app_frame_emitter.emit(frame)

    def refresh(self) -> None:
        """Force the watcher thread to drop the current device and rescan.

        Some apps (notably Steam) re-enumerate gamepads when they exit:
        the kernel replaces /dev/input/eventX without our blocking read
        ever seeing an error, so the watcher silently stops receiving
        events. Calling refresh() after such an app quits forces a
        clean rebind without surfacing a fake disconnect to the UI.
        """
        with self._lock:
            if self._device is not None:
                self._refresh_requested = True

    # ── Internal ───────────────────────────────────────────────────────────

    def _emit_due_repeat_while_kasual_owns_the_pad(self) -> None:
        if self._stack.suppressed:
            self._interpreter.emit_due_repeat()

    def _read_timeout_with_repeat_due(self, default: float) -> float:
        if not self._stack.suppressed:
            return default
        return self._interpreter.repeat_timeout(default)

    def _loop(self) -> None:
        device: InputDevice | None = None
        virtual_pad: VirtualPad | None = None
        was_connected = False
        # Set when a refresh is in progress; if no new device is found
        # within REFRESH_GRACE_SECONDS we fall back to a real disconnect.
        refresh_started_at: float | None = None

        REFRESH_GRACE_SECONDS = 3.0
        SELECT_TIMEOUT        = 0.25

        while True:
            # ── Search for gamepad ────────────────────────────────────────
            if device is None:
                self._forget_the_pad_state()

                if virtual_pad is not None:
                    virtual_pad.close()
                    virtual_pad = None

                grabbed = self._grab_preferred_pad()
                found = grabbed is not None
                if found:
                    device, virtual_pad = grabbed
                    with self._lock:
                        self._device = device
                        self._refresh_requested = False
                    if not was_connected:
                        was_connected = True
                        self._hop_connected(self._layout.family)
                    refresh_started_at = None

                if not found and refresh_started_at is not None and was_connected:
                    # Give up the optimistic "still connected" state after a grace period.
                    if time.monotonic() - refresh_started_at > REFRESH_GRACE_SECONDS:
                        logger.info("Gamepad refresh — no device after %.1fs, signalling disconnect",
                                    REFRESH_GRACE_SECONDS)
                        was_connected = False
                        self._hop_disconnected()
                        refresh_started_at = None

            # ── Read events ───────────────────────────────────────────────
            if device and virtual_pad:
                try:
                    while True:
                        # Honour refresh requests from other threads.
                        with self._lock:
                            if self._refresh_requested:
                                self._refresh_requested = False
                                refresh_now = True
                            else:
                                refresh_now = False
                        if refresh_now:
                            logger.info("Gamepad refresh — closing %s and rescanning", device.path)
                            self._forget_the_pad_state()
                            refresh_started_at = time.monotonic()
                            try:
                                device.close()
                            except Exception as exc:
                                logger.debug("Closing %s failed: %s", device.path, exc)
                            device = None
                            with self._lock:
                                self._device = None
                            break

                        if self._stack.suppressed:
                            virtual_pad.let_go()

                        timeout = self._read_timeout_with_repeat_due(SELECT_TIMEOUT)
                        readable, _, _ = select.select([device, virtual_pad], [], [], timeout)
                        if virtual_pad in readable:
                            virtual_pad.relay_rumble()
                        else:
                            virtual_pad.answer_unannounced_rumble()
                        if device not in readable:
                            self._emit_due_repeat_while_kasual_owns_the_pad()
                            continue

                        for ev in device.read():
                            if ev.type == ecodes.EV_SYN:
                                self._finish_frame()
                                virtual_pad.end_frame()

                            else:
                                self._take(ev, virtual_pad)

                        self._emit_due_repeat_while_kasual_owns_the_pad()

                except OSError:
                    self._forget_the_pad_state()
                    logger.info("Gamepad disconnected")
                    device = None
                    with self._lock:
                        self._device = None
                        self._refresh_requested = False
                    was_connected = False
                    refresh_started_at = None
                    self._hop_disconnected()
            else:
                time.sleep(1)

    def _grab_preferred_pad(self) -> tuple[InputDevice, VirtualPad] | None:
        grabbed = None
        for device, layout in self._pads_by_preference():
            if grabbed is None:
                grabbed = self._grab(device, layout)
            else:
                device.close()
        return grabbed

    @staticmethod
    def _pads_by_preference() -> list[tuple[InputDevice, PadLayout]]:
        pads = []
        for path in list_devices():
            try:
                device = InputDevice(path)
            except OSError as exc:
                logger.debug("Cannot open %s: %s", path, exc)
                continue
            layout = grabbable_layout(device)
            if layout is None:
                device.close()
            else:
                pads.append((device, layout))
        return sorted(pads, key=lambda pad: pad[1].generic)

    def _grab(self, device: InputDevice, layout: PadLayout) -> tuple[InputDevice, VirtualPad] | None:
        try:
            device.grab()
            virtual_pad = VirtualPad.mirroring(device, layout)
        except Exception as exc:
            logger.debug("Omitted device %s: %s", device.path, exc)
            self._release_grab_and_close(device)
            return None
        self._layout = layout
        logger.info(
            "Grabbed: %s [driver %s, %s layout]  →  virtual: %s",
            device.name, layout.driver or "unknown",
            "generic" if layout.generic else "gamepad", virtual_pad.path,
        )
        return device, virtual_pad

    @staticmethod
    def _release_grab_and_close(device: InputDevice) -> None:
        try:
            device.close()
        except Exception as exc:
            logger.debug("Releasing %s failed: %s", device.path, exc)

    def _take(self, ev: InputEvent, virtual_pad: VirtualPad) -> None:
        if self._is_listened_to():
            self._listen(ev)
            return
        forwarding = self._forwarding_of(ev)
        if forwarding is Forwarding.AS_IT_HAPPENS:
            if not self._stack.suppressed:
                virtual_pad.forward(ev)
            self._translate(ev)
        elif forwarding is Forwarding.AS_A_CLICK:
            virtual_pad.click(ev.code)
            self._click_in_the_app_frames(ev.code)

    def _listen(self, ev: InputEvent) -> None:
        if ev.type == ecodes.EV_KEY and ev.code == ecodes.BTN_MODE:
            self._hop_heard(RecallButton.HOME, ev.value != 0)
        else:
            self._translate(ev)

    def _forwarding_of(self, ev: InputEvent) -> Forwarding:
        if ev.type != ecodes.EV_KEY:
            return Forwarding.AS_IT_HAPPENS
        if ev.code == ecodes.BTN_MODE:
            return self._forwarding_by(self._home.press, self._home.release, ev.value)
        button = RECALL_BUTTON_OF.get(self._layout.buttons.get(ev.code))
        if button is None:
            return Forwarding.AS_IT_HAPPENS
        return self._forwarding_by(
            partial(self._chords.press, button), partial(self._chords.release, button), ev.value)

    def _forwarding_by(self, press: Callable[..., Forwarding], release: Callable[..., Forwarding],
                       value: int) -> Forwarding:
        kasual_active = self._stack.suppressed
        if value == 1:
            return press(kasual_active=kasual_active, trigger=self._trigger_in_effect())
        if value == 0:
            return release(suppressed=kasual_active)
        return Forwarding.AS_IT_HAPPENS

    def _click_in_the_app_frames(self, code: int) -> None:
        button = self._layout.buttons.get(code)
        if button is not None:
            self._app_frame_hop.emit(PadFrame(pressed=[button]))
            self._app_frame_hop.emit(PadFrame(released=[button]))

    def _translate(self, ev: InputEvent) -> None:
        if ev.type == ecodes.EV_KEY:
            self._translate_key(ev)
        elif ev.type == ecodes.EV_ABS:
            self._translate_axis(ev)

    def _translate_key(self, ev: InputEvent) -> None:
        if ev.code in DPAD_KEYS:
            dpad_axis, deflection = DPAD_KEYS[ev.code]
            self._frame.analogs[dpad_axis] = deflection if ev.value else 0.0
            return
        button = self._layout.buttons.get(ev.code)
        if button is None:
            return
        if ev.value == 1:
            self._frame.pressed.append(button)
        elif ev.value == 0:
            self._frame.released.append(button)

    def _translate_axis(self, ev: InputEvent) -> None:
        analog = self._layout.analogs.get(ev.code)
        if analog is not None:
            self._frame.analogs[analog.control] = analog.normalized(ev.value)

    def _finish_frame(self) -> None:
        frame, self._frame = self._frame, PadFrame()
        if not frame:
            return
        if self._is_listened_to():
            self._hop_heard_in(frame)
            return
        self._watch_the_dpad_for_chords(frame)
        feed(self._interpreter, frame)
        app_owns_the_pad = not self._stack.suppressed
        if app_owns_the_pad:
            self._app_frame_hop.emit(frame)

    def _forget_the_pad_state(self) -> None:
        self._frame = PadFrame()
        self._forget_what_is_held()

    def _forget_what_is_held(self) -> None:
        super()._forget_what_is_held()
        self._interpreter.reset()
        self._home.cancel()
