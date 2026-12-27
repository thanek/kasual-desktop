"""Windows gamepad implementation using pygame.

Cooperative model — there is no exclusive grab on Windows without a kernel
driver, so every app sees gamepad events simultaneously. BTN_MODE therefore
always triggers the Home overlay rather than being intercepted, which is fine
since Kasual is the only active shell anyway.

The shared `PadControl` / `GamepadSignals` plumbing — the handler stack, the
observer emitters and the background-thread → GUI-thread hops — lives in
:class:`BaseGamepadWatcher`; this adapter adds only the pygame read loop.
"""

import logging
import threading
import time

import pygame

from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadFrame, feed
from kasual_kit.pad_interpreter import PadInterpreter
from kasual_kit.pygame_pad import PygamePad
from domain.input.recall import RecallTrigger
from domain.input.vocabulary import Trigger
from infrastructure.common.input.gamepad_watcher_base import BaseGamepadWatcher
from infrastructure.windows.input.steam_menu import SteamMenu
from infrastructure.windows.wm import foreground

logger = logging.getLogger(__name__)

_POLLS_PER_SECOND = 60

_STEAM_REACTS_TO_GUIDE_WITHIN_S = 1.0
_STEAM_IGNORES_GUIDE_HELD_FOR_S = 1.25
_HOLD_LEFT_ALONE_BY_STEAM_S = _STEAM_IGNORES_GUIDE_HELD_FOR_S + 0.05

_MAY_HAND_THE_SCREEN_TO_AN_APP = frozenset({PadButton.SOUTH, PadButton.EAST})


class WindowsGamepadWatcher(BaseGamepadWatcher):
    """Reads events from a gamepad using pygame in a background thread.

    On Windows, gamepads are cooperative — all applications see all events. We
    don't use grab() because Windows doesn't support it without a kernel driver,
    so events are surfaced via the base's GUI-thread hops but never intercepted.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = True

        # BTN_MODE recall policy: per the foreground app's trigger, a quick guide
        # press is left to the app (e.g. Steam's own menu — the controller is
        # cooperative on Windows, so Steam sees it natively) and only a ~1.3 s HOLD
        # opens the Kasual menu. When Kasual itself is in control (a handler on the
        # stack) recall is always immediate. The hold timer fires on_recall on a
        # background thread; the base's btn-mode hop marshals it to the GUI thread.
        self._app_trigger = Trigger.CLICK
        self._awaiting_release: set[PadButton] = set()
        self._guide_held = False
        self._guide_released_at = float("-inf")
        self._window_guide_was_pressed_over = 0
        self._steam_menu = SteamMenu()
        self._recall = RecallTrigger(
            on_recall=self._recall_kasual_desktop, hold_seconds=_HOLD_LEFT_ALONE_BY_STEAM_S)

        self._interpreter = PadInterpreter(
            on_event=self._hop_nav, on_home_chord=self._hop_btn_mode,
        )
        self._pad = PygamePad(
            on_connected=self._take_connection,
            on_disconnected=self._take_disconnection,
            on_frame=self._take_frame,
            on_guide=self._take_guide,
        )

        self._thread = threading.Thread(target=self._loop, daemon=True, name="windows-gamepad-watcher")
        self._thread.start()

        logger.info("WindowsGamepadWatcher started")

    def _loop(self) -> None:
        clock = pygame.time.Clock()
        while self._running:
            clock.tick(_POLLS_PER_SECOND)
            try:
                self._pad.poll()
            except pygame.error as exc:
                logger.warning("Reading the gamepad failed: %s", exc)
            self._interpreter.emit_due_repeat()

    def _take_connection(self, family: PadFamily) -> None:
        logger.info("Gamepad connected: %s family", family)
        self._hop_connected(family)

    def _take_disconnection(self) -> None:
        logger.info("Gamepad disconnected")
        self._forget_what_is_held()
        self._hop_disconnected()

    def _take_frame(self, frame: PadFrame) -> None:
        feed(self._interpreter, self._with_presses_an_app_could_still_see_held_back(frame))

    def _with_presses_an_app_could_still_see_held_back(self, frame: PadFrame) -> PadFrame:
        held_back = _MAY_HAND_THE_SCREEN_TO_AN_APP.intersection(frame.pressed) if self._stack else set()
        self._awaiting_release |= held_back
        due = self._awaiting_release.intersection(frame.released)
        self._awaiting_release -= due
        return PadFrame(
            pressed=[button for button in frame.pressed if button not in held_back] + list(due),
            released=frame.released,
            analogs=frame.analogs,
        )

    def guide_held(self) -> bool:
        return self._guide_held

    def guide_in_use(self) -> bool:
        since_release = time.monotonic() - self._guide_released_at
        return self._guide_held or since_release < _STEAM_REACTS_TO_GUIDE_WITHIN_S

    def window_guide_was_pressed_over(self) -> int:
        return self._window_guide_was_pressed_over

    def _take_guide(self, held: bool) -> None:
        if self._guide_held and not held:
            self._guide_released_at = time.monotonic()
        self._guide_held = held
        if held:
            self._window_guide_was_pressed_over = foreground.current_window()
            self._note_whose_press_it_is()
            self._recall.press(kasual_active=bool(self._stack), trigger=self._app_trigger)
        else:
            self._recall.release(suppressed=bool(self._stack))

    def _note_whose_press_it_is(self) -> None:
        if self._stack or self._app_trigger == Trigger.CLICK:
            self._steam_menu.forget_guide()
        else:
            self._steam_menu.guide_went_down()

    def _recall_kasual_desktop(self) -> None:
        self._steam_menu.close_if_guide_opened_it()
        self._hop_btn_mode()

    def _forget_what_is_held(self) -> None:
        self._interpreter.reset()
        self._awaiting_release.clear()
        self._recall.cancel()
        self._guide_held = False

    def set_app_btn_mode_trigger(self, trigger: str) -> None:
        """Set how BTN_MODE recalls the Kasual menu for the current foreground:
        ``Trigger.CLICK`` (immediate) or ``Trigger.HOLD_1S`` (require a ~1 s hold,
        leaving a quick press to the app). Driven by AppLifecycle as apps come and
        go; the trigger stays put for a whole app session (so a launcher's child
        games inherit it) until the Desktop is reactivated (reset to CLICK)."""
        self._app_trigger = trigger

    def refresh(self) -> None:
        self._forget_what_is_held()

    def shutdown(self):
        self._running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.0)
        pygame.quit()
