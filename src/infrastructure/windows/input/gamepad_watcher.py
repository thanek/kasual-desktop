"""Windows gamepad implementation using pygame.

Cooperative model — there is no exclusive grab on Windows without a kernel
driver, so every app sees gamepad events simultaneously, those that recall the
Home menu included.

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
from domain.input.recall_buttons import RECALL_BUTTON_OF, RecallButton
from domain.input.recall_shortcut import RecallShortcut
from domain.input.vocabulary import HOME_ALONE, Trigger
from infrastructure.common.input.gamepad_watcher_base import BaseGamepadWatcher
from infrastructure.windows.input.steam_menu import SteamMenu
from infrastructure.windows.wm import foreground

logger = logging.getLogger(__name__)

_POLLS_PER_SECOND = 60

_STEAM_REACTS_TO_GUIDE_WITHIN_S = 1.0
_STEAM_IGNORES_GUIDE_HELD_FOR_S = 1.25
_HOLD_LEFT_ALONE_BY_STEAM_S = _STEAM_IGNORES_GUIDE_HELD_FOR_S + 0.05

_MAY_HAND_THE_SCREEN_TO_AN_APP = frozenset({PadButton.SOUTH, PadButton.EAST})


def _recall_buttons(buttons: list[PadButton]) -> list[RecallButton]:
    return [RECALL_BUTTON_OF[button] for button in buttons if button in RECALL_BUTTON_OF]


class WindowsGamepadWatcher(BaseGamepadWatcher):
    """Reads events from a gamepad using pygame in a background thread.

    On Windows, gamepads are cooperative — all applications see all events. We
    don't use grab() because Windows doesn't support it without a kernel driver,
    so events are surfaced via the base's GUI-thread hops but never intercepted.
    """

    def __init__(self, recall_shortcut: RecallShortcut | None = None, parent=None):
        super().__init__(recall_shortcut, parent)
        self._running = True

        self._awaiting_release: set[PadButton] = set()
        self._guide_held = False
        self._guide_released_at = float("-inf")
        self._window_guide_was_pressed_over = 0
        self._steam_menu = SteamMenu()
        self._home = RecallTrigger(
            HOME_ALONE, on_recall=self._recall_kasual_desktop, hold_seconds=_HOLD_LEFT_ALONE_BY_STEAM_S)

        self._interpreter = PadInterpreter(on_event=self._hop_nav)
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
        if self._is_listened_to():
            self._hop_heard_in(frame)
            return
        self._watch_for_chords(frame)
        feed(self._interpreter, self._with_presses_an_app_could_still_see_held_back(frame))

    def _watch_for_chords(self, frame: PadFrame) -> None:
        kasual_active = bool(self._stack)
        for button in _recall_buttons(frame.pressed):
            self._chords.press(button, kasual_active=kasual_active, trigger=self._trigger_in_effect())
        for button in _recall_buttons(frame.released):
            self._chords.release(button, suppressed=kasual_active)
        self._watch_the_dpad_for_chords(frame)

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
        if self._is_listened_to():
            self._hop_heard(RecallButton.HOME, held)
        elif held:
            self._window_guide_was_pressed_over = foreground.current_window()
            self._note_whose_press_it_is()
            self._home.press(kasual_active=bool(self._stack), trigger=self._trigger_in_effect())
        else:
            self._home.release(suppressed=bool(self._stack))

    def _note_whose_press_it_is(self) -> None:
        if not self._stack and self._trigger_in_effect() is Trigger.HOME_HOLD:
            self._steam_menu.guide_went_down()
        else:
            self._steam_menu.forget_guide()

    def _recall_kasual_desktop(self) -> None:
        self._steam_menu.close_if_guide_opened_it()
        self._hop_btn_mode()

    def _forget_what_is_held(self) -> None:
        super()._forget_what_is_held()
        self._interpreter.reset()
        self._awaiting_release.clear()
        self._home.cancel()
        self._guide_held = False

    def refresh(self) -> None:
        self._forget_what_is_held()

    def shutdown(self):
        self._running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.0)
        pygame.quit()
