import logging
import select
import threading
import time

from PyQt6.QtCore import QObject
from evdev import InputDevice, InputEvent, UInput, ecodes, list_devices

from domain.input.pad_interpreter import PadInterpreter
from domain.input.recall import RecallTrigger
from domain.input.vocabulary import Trigger
from infrastructure.common.input.gamepad_watcher_base import BaseGamepadWatcher
from infrastructure.linux.input.pad_layout import NO_PAD, PadLayout, read_pad_layout

logger = logging.getLogger(__name__)

VIRTUAL_DEVICE_NAME   = "kasual-vpad"


def grabbable_layout(device: InputDevice) -> PadLayout | None:
    if device.name == VIRTUAL_DEVICE_NAME:
        return None
    return read_pad_layout(device)


class GamepadWatcher(BaseGamepadWatcher):
    """Reads events from a physical gamepad (evdev) in a background thread.

    The shared `PadControl` / `GamepadSignals` plumbing lives in
    :class:`BaseGamepadWatcher`; this adapter adds the Linux device handling.

    The gamepad is always grabbed exclusively. All events except BTN_MODE are
    forwarded to a virtual gamepad (UInput, name: VIRTUAL_DEVICE_NAME), which
    external applications (e.g. Steam) consume. Navigation events are translated
    and surfaced via the base's GUI-thread hops; BTN_MODE is observed separately
    (not forwarded to the stack or virtual gamepad).
    """

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._recall = RecallTrigger(on_recall=self._hop_btn_mode)
        self._interpreter = PadInterpreter(
            on_event=self._hop_nav, on_home_chord=self._hop_btn_mode,
        )

        self._lock = threading.Lock()
        self._app_btn_mode_trigger: str               = Trigger.CLICK
        self._device: InputDevice | None              = None
        self._refresh_requested: bool                 = False
        self._layout: PadLayout                       = NO_PAD

        threading.Thread(target=self._loop, daemon=True, name="gamepad-watcher").start()

    # ── PadControl extras (Linux-specific) ─────────────────────────────────────

    def set_app_btn_mode_trigger(self, trigger: str) -> None:
        """Set the BTN_MODE recall trigger for the currently active app.

        trigger: Trigger.CLICK   — fire immediately on press (default)
                 Trigger.HOLD_1S — require a hold (see RecallTrigger.HOLD_SECONDS)
        """
        with self._lock:
            self._app_btn_mode_trigger = trigger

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
        uinput: UInput | None      = None
        was_connected = False
        # Set when a refresh is in progress; if no new device is found
        # within REFRESH_GRACE_SECONDS we fall back to a real disconnect.
        refresh_started_at: float | None = None

        REFRESH_GRACE_SECONDS = 3.0
        SELECT_TIMEOUT        = 0.25

        while True:
            # ── Search for gamepad ────────────────────────────────────────
            if device is None:
                self._interpreter.reset()

                if uinput is not None:
                    try:
                        uinput.close()
                    except Exception as exc:
                        logger.debug("Closing virtual pad failed: %s", exc)
                    uinput = None

                grabbed = self._grab_preferred_pad()
                found = grabbed is not None
                if found:
                    device, uinput = grabbed
                    with self._lock:
                        self._device = device
                        self._refresh_requested = False
                    if not was_connected:
                        was_connected = True
                        self._hop_connected()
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
            if device:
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
                            self._recall.cancel()
                            self._interpreter.reset()
                            refresh_started_at = time.monotonic()
                            try:
                                device.close()
                            except Exception as exc:
                                logger.debug("Closing %s failed: %s", device.path, exc)
                            device = None
                            with self._lock:
                                self._device = None
                            break

                        timeout = self._read_timeout_with_repeat_due(SELECT_TIMEOUT)
                        r, _, _ = select.select([device.fd], [], [], timeout)
                        if not r:
                            self._emit_due_repeat_while_kasual_owns_the_pad()
                            continue

                        for ev in device.read():
                            if ev.type == ecodes.EV_SYN:
                                self._interpreter.end_of_frame()
                                if uinput:
                                    uinput.syn()

                            elif ev.type == ecodes.EV_KEY and ev.code == ecodes.BTN_MODE:
                                # Never forwarded in real-time; the recall policy decides
                                # press → menu now / hold / nothing. A short press that
                                # didn't recall is forwarded on release as a synthetic
                                # press+release, so Steam still reacts to it.
                                if ev.value == 1:
                                    with self._lock:
                                        trigger = self._app_btn_mode_trigger
                                    self._recall.press(
                                        kasual_active=self._stack.suppressed,
                                        trigger=trigger,
                                    )
                                elif ev.value == 0:
                                    forward = self._recall.release(
                                        suppressed=self._stack.suppressed
                                    )
                                    if forward and uinput:
                                        uinput.write(ecodes.EV_KEY, ecodes.BTN_MODE, 1)
                                        uinput.syn()
                                        uinput.write(ecodes.EV_KEY, ecodes.BTN_MODE, 0)
                                        uinput.syn()

                            else:
                                # Forward to virtual gamepad (unless our UI is active)
                                if uinput and not self._stack.suppressed:
                                    uinput.write(ev.type, ev.code, ev.value)
                                self._translate(ev)

                        self._emit_due_repeat_while_kasual_owns_the_pad()

                except OSError:
                    self._recall.cancel()
                    self._interpreter.reset()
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

    def _grab_preferred_pad(self) -> tuple[InputDevice, UInput] | None:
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

    def _grab(self, device: InputDevice, layout: PadLayout) -> tuple[InputDevice, UInput] | None:
        try:
            device.grab()
            uinput = UInput.from_device(device, name=VIRTUAL_DEVICE_NAME)
        except Exception as exc:
            logger.debug("Omitted device %s: %s", device.path, exc)
            self._release_grab_and_close(device)
            return None
        self._layout = layout
        # uinput.device is None until udev has settled.
        virtual_path = getattr(uinput.device, "path", "?")
        logger.info(
            "Grabbed: %s [driver %s, %s layout]  →  virtual: %s",
            device.name, layout.driver or "unknown",
            "generic" if layout.generic else "gamepad", virtual_path,
        )
        return device, uinput

    @staticmethod
    def _release_grab_and_close(device: InputDevice) -> None:
        try:
            device.close()
        except Exception as exc:
            logger.debug("Releasing %s failed: %s", device.path, exc)

    def _translate(self, ev: InputEvent) -> None:
        if ev.type == ecodes.EV_KEY:
            self._translate_key(ev)
        elif ev.type == ecodes.EV_ABS:
            self._translate_axis(ev)

    def _translate_key(self, ev: InputEvent) -> None:
        button = self._layout.buttons.get(ev.code)
        if button is None:
            return
        if ev.value == 1:
            self._interpreter.press(button)
        elif ev.value == 0:
            self._interpreter.release(button)

    def _translate_axis(self, ev: InputEvent) -> None:
        direction = self._layout.directions.get(ev.code)
        if direction is not None:
            self._interpreter.tilt(direction.axis, direction.span.deflection(ev.value))
            return
        trigger = self._layout.triggers.get(ev.code)
        if trigger is not None:
            self._interpreter.pull(trigger.trigger, trigger.span.pull(ev.value))
