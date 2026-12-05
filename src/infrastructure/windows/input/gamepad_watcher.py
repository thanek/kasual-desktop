"""Windows gamepad implementation using pygame.

Cooperative model — there is no exclusive grab on Windows without a kernel
driver, so every app sees gamepad events simultaneously. BTN_MODE therefore
always triggers the Home overlay rather than being intercepted, which is fine
since Kasual is the only active shell anyway.

Uses JOY* events (joystick API), which work with most controllers including
8BitDo, Xbox, and PlayStation (via XInput).

The shared `PadControl` / `GamepadSignals` plumbing — the handler stack, the
observer emitters and the background-thread → GUI-thread hops — lives in
:class:`BaseGamepadWatcher`; this adapter adds only the pygame read loop.
"""

import logging
import threading

import pygame

from kasual_kit.pad_controls import PadAxis, PadButton, PadTrigger
from kasual_kit.pad_interpreter import PadInterpreter
from domain.input.recall import RecallTrigger
from domain.input.vocabulary import Trigger
from infrastructure.common.input.gamepad_watcher_base import BaseGamepadWatcher

logger = logging.getLogger(__name__)

AXIS_LEFT_X = 0
AXIS_LEFT_Y = 1
AXIS_RIGHT_Y = 3
# SDL/XInput triggers rest at -1.0 or 0.0 depending on the backend; both sit below the pull reset.
AXIS_LT = 4
AXIS_RT = 5

# Standard XInput/SDL button indices (verified on an 8BitDo Ultimate in X-input mode).
BTN_SOUTH = 0    # A
BTN_EAST = 1     # B
BTN_WEST = 2     # X
BTN_NORTH = 3    # Y
BTN_TL = 4       # LB
BTN_TR = 5       # RB
BTN_SELECT = 6   # Back / View
BTN_START = 7    # Start / Menu
BTN_MODE = 10    # Guide / Home

DPAD_HAT = 0
DPAD_CENTERED = (0, 0)


class WindowsGamepadWatcher(BaseGamepadWatcher):
    """Reads events from a gamepad using pygame in a background thread.

    On Windows, gamepads are cooperative — all applications see all events. We
    don't use grab() because Windows doesn't support it without a kernel driver,
    so events are surfaced via the base's GUI-thread hops but never intercepted.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = True
        self._joystick = None

        # BTN_MODE recall policy: per the foreground app's trigger, a quick guide
        # press is left to the app (e.g. Steam's own menu — the controller is
        # cooperative on Windows, so Steam sees it natively) and only a ~1 s HOLD
        # opens the Kasual menu. When Kasual itself is in control (a handler on the
        # stack) recall is always immediate. The hold timer fires on_recall on a
        # background thread; the base's btn-mode hop marshals it to the GUI thread.
        self._app_trigger = Trigger.CLICK
        self._recall = RecallTrigger(on_recall=self._hop_btn_mode)

        pygame.init()
        pygame.joystick.init()
        pygame.display.init()

        self._interpreter = PadInterpreter(
            on_event=self._hop_nav, on_home_chord=self._hop_btn_mode,
        )
        self._dpad = DPAD_CENTERED

        self._thread = threading.Thread(target=self._loop, daemon=True, name="windows-gamepad-watcher")
        self._thread.start()

        logger.info("WindowsGamepadWatcher started")

    def _loop(self):
        clock = pygame.time.Clock()
        # Loop-thread connection guard (dedupe duplicate device events). The
        # base's `self._connected` is GUI-thread-owned for late-subscriber
        # replay, so it must not be read here — the hop only flips it later.
        was_connected = False

        while self._running:
            clock.tick(60)

            try:
                events = pygame.event.get()
            except Exception as e:
                logger.warning("Error getting pygame events: %s", e)
                continue

            for event in events:
                if event.type == pygame.JOYDEVICEADDED:
                    joy_id = event.device_index
                    logger.info("Gamepad connected: %d", joy_id)
                    if not was_connected:
                        was_connected = True
                        self._joystick = pygame.joystick.Joystick(joy_id)
                        self._joystick.init()
                        logger.info("Joystick initialized: %s", self._joystick.get_name())
                        self._hop_connected()

                elif event.type == pygame.JOYDEVICEREMOVED:
                    logger.info("Gamepad disconnected")
                    if was_connected:
                        was_connected = False
                        self._joystick = None
                        self._dpad = DPAD_CENTERED
                        self._interpreter.reset()
                        self._recall.cancel()
                        self._hop_disconnected()

                elif event.type == pygame.JOYBUTTONDOWN:
                    self._handle_button_down(event.button)

                elif event.type == pygame.JOYBUTTONUP:
                    self._handle_button_up(event.button)

                elif event.type == pygame.JOYAXISMOTION:
                    self._handle_axis(event.axis, event.value)

                elif event.type == pygame.JOYHATMOTION:
                    self._handle_hat(event.hat, event.value)

            self._interpreter.emit_due_repeat()

    _PYGAME_TO_PAD_BUTTON = {
        BTN_SOUTH:  PadButton.SOUTH,
        BTN_EAST:   PadButton.EAST,
        BTN_WEST:   PadButton.WEST,
        BTN_NORTH:  PadButton.NORTH,
        BTN_TL:     PadButton.TL,
        BTN_TR:     PadButton.TR,
        BTN_START:  PadButton.START,
        BTN_SELECT: PadButton.SELECT,
    }

    def _handle_button_down(self, button: int):
        logger.debug("Button down: %d", button)
        if button == BTN_MODE:
            self._recall.press(kasual_active=bool(self._stack), trigger=self._app_trigger)
            return
        pad_button = self._PYGAME_TO_PAD_BUTTON.get(button)
        if pad_button is not None:
            self._interpreter.press(pad_button)

    def _handle_button_up(self, button: int):
        if button == BTN_MODE:
            # The app saw the guide press itself: the controller is cooperative on Windows.
            self._recall.release(suppressed=bool(self._stack))
            return
        pad_button = self._PYGAME_TO_PAD_BUTTON.get(button)
        if pad_button is not None:
            self._interpreter.release(pad_button)

    def _handle_axis(self, axis: int, value: float):
        if axis == AXIS_LEFT_X:
            self._interpreter.tilt(PadAxis.HORIZONTAL, value)
        elif axis == AXIS_LEFT_Y:
            self._interpreter.tilt(PadAxis.VERTICAL, value)
        elif axis == AXIS_RIGHT_Y:
            self._interpreter.tilt(PadAxis.SCROLL, value)
        elif axis == AXIS_LT:
            self._interpreter.pull(PadTrigger.LEFT, value)
        elif axis == AXIS_RT:
            self._interpreter.pull(PadTrigger.RIGHT, value)
        self._interpreter.end_of_frame()

    def _handle_hat(self, hat: int, value: tuple[int, int]):
        if hat != DPAD_HAT:
            return
        (x, y_up), (was_x, was_y_up) = value, self._dpad
        self._dpad = value
        if x != was_x:
            self._interpreter.tilt(PadAxis.HORIZONTAL, x)
        if y_up != was_y_up:
            self._interpreter.tilt(PadAxis.VERTICAL, -y_up)
        self._interpreter.end_of_frame()

    def set_app_btn_mode_trigger(self, trigger: str) -> None:
        """Set how BTN_MODE recalls the Kasual menu for the current foreground:
        ``Trigger.CLICK`` (immediate) or ``Trigger.HOLD_1S`` (require a ~1 s hold,
        leaving a quick press to the app). Driven by AppLifecycle as apps come and
        go; the trigger stays put for a whole app session (so a launcher's child
        games inherit it) until the Desktop is reactivated (reset to CLICK)."""
        self._app_trigger = trigger

    def refresh(self) -> None:
        self._interpreter.reset()
        self._recall.cancel()
        pygame.joystick.quit()
        pygame.joystick.init()

    def shutdown(self):
        self._running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.0)
        pygame.quit()
