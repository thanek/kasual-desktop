"""Unit tests for WindowsGamepadWatcher (pygame implementation).

How SDL's events become pad frames is covered by test_pygame_pad.py; here the
watcher gets ready frames, the way PygamePad hands them over.
"""

from unittest.mock import MagicMock, patch

import pytest

pytest.importorskip("pygame")

from infrastructure.windows.input.gamepad_watcher import WindowsGamepadWatcher
from kasual_kit.navigation import Event
from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog, PadFrame
from domain.input.vocabulary import Trigger


@pytest.fixture
def mock_watcher(qapp):
    with patch("infrastructure.windows.input.gamepad_watcher.threading.Thread"), \
         patch("infrastructure.windows.input.gamepad_watcher.PygamePad"):
        gw = WindowsGamepadWatcher()
    yield gw
    gw._recall.cancel()
    gw._interpreter.reset()


@pytest.fixture
def received(mock_watcher):
    received = []
    mock_watcher.push_handler(received.append)
    return received


# ── Stos handlerów ─────────────────────────────────────────────────────────────

class TestHandlerStack:
    def test_push_then_top_handler(self, mock_watcher):
        h1 = lambda e: None
        h2 = lambda e: None
        mock_watcher.push_handler(h1)
        assert mock_watcher.top_handler() is h1
        mock_watcher.push_handler(h2)
        assert mock_watcher.top_handler() is h2

    def test_pop_removes_handler(self, mock_watcher):
        h1 = lambda e: None
        h2 = lambda e: None
        mock_watcher.push_handler(h1)
        mock_watcher.push_handler(h2)
        mock_watcher.pop_handler(h2)
        assert mock_watcher.top_handler() is h1

    def test_pop_only_handler_empties_stack(self, mock_watcher):
        h = lambda e: None
        mock_watcher.push_handler(h)
        mock_watcher.pop_handler(h)
        assert mock_watcher.top_handler() is None

    def test_push_dedup_moves_existing_to_top(self, mock_watcher):
        # push_handler removes an existing entry before appending — a handler
        # pushed twice sits on top, not duplicated.
        h1 = lambda e: None
        h2 = lambda e: None
        mock_watcher.push_handler(h1)
        mock_watcher.push_handler(h2)
        mock_watcher.push_handler(h1)   # already in the stack
        assert mock_watcher.top_handler() is h1
        mock_watcher.pop_handler(h1)
        assert mock_watcher.top_handler() is h2   # h2 still there, not h1

    def test_pop_unregistered_is_noop(self, mock_watcher):
        h = lambda e: None
        mock_watcher.pop_handler(h)   # nie powinno rzucać
        assert mock_watcher.top_handler() is None


# ── _dispatch / inject ────────────────────────────────────────────────────────

class TestDispatch:
    def test_calls_top_handler_after_qt_hop(self, mock_watcher, qapp):
        received = []
        mock_watcher.push_handler(lambda e: received.append(e))
        mock_watcher._dispatch(Event.SELECT)
        qapp.processEvents()
        assert received == [Event.SELECT]

    def test_calls_only_top_handler(self, mock_watcher, qapp):
        bottom = []
        top = []
        mock_watcher.push_handler(lambda e: bottom.append(e))
        mock_watcher.push_handler(lambda e: top.append(e))
        mock_watcher._dispatch(Event.UP)
        qapp.processEvents()
        assert top == [Event.UP]
        assert bottom == []

    def test_noop_when_stack_empty(self, mock_watcher, qapp):
        mock_watcher._dispatch(Event.DOWN)   # nie powinno rzucać
        qapp.processEvents()

    def test_inject_routes_to_dispatch(self, mock_watcher, qapp):
        received = []
        mock_watcher.push_handler(lambda e: received.append(e))
        mock_watcher.inject(Event.CANCEL)
        qapp.processEvents()
        assert received == [Event.CANCEL]


# ── Ramki z pada ──────────────────────────────────────────────────────────────

class TestPadFrames:
    def test_button_navigates(self, mock_watcher, received, qapp):
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.SOUTH]))
        qapp.processEvents()
        assert received == [Event.SELECT]

    def test_dpad_navigates(self, mock_watcher, received, qapp):
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.DPAD_X: -1.0}))
        qapp.processEvents()
        assert received == [Event.LEFT]

    def test_trigger_changes_the_volume(self, mock_watcher, received, qapp):
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.RIGHT_TRIGGER: 0.9}))
        qapp.processEvents()
        assert received == [Event.VOLUME_UP]

    def test_start_with_select_held_recalls_kasual_desktop(self, mock_watcher, qapp):
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.SELECT]))
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.START]))
        qapp.processEvents()
        assert fired == [True]


# ── BTN_MODE — logika triggera ─────────────────────────────────────────────────

class TestBtnModeTrigger:
    def test_default_trigger_is_click(self, mock_watcher):
        assert mock_watcher._app_trigger == Trigger.CLICK

    def test_set_app_btn_mode_trigger_stores_value(self, mock_watcher):
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOLD_1S)
        assert mock_watcher._app_trigger == Trigger.HOLD_1S

    def test_recall_immediate_when_kasual_active(self, mock_watcher, qapp):
        """With a handler on the stack (Kasual active), BTN_MODE recalls the
        menu immediately regardless of the app trigger."""
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher.push_handler(lambda e: None)   # Kasual active
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOLD_1S)
        mock_watcher._take_guide(True)
        qapp.processEvents()
        assert fired == [True]

    def test_recall_hold_arms_when_kasual_inactive(self, mock_watcher, qapp):
        """No handler on the stack + HOLD_1S trigger → a press does NOT fire
        btn_mode immediately; the hold timer (in RecallTrigger) is armed."""
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOLD_1S)
        # Stack is empty → kasual_active=False.
        mock_watcher._take_guide(True)
        qapp.processEvents()
        assert fired == []   # hold not elapsed

    def test_recall_click_when_kasual_inactive(self, mock_watcher, qapp):
        """No handler on the stack + CLICK trigger → a press fires btn_mode
        immediately (the app gets the press too — cooperative controller)."""
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher.set_app_btn_mode_trigger(Trigger.CLICK)
        mock_watcher._take_guide(True)
        qapp.processEvents()
        assert fired == [True]

    def test_trigger_btn_mode_emits_directly(self, mock_watcher, qapp):
        """trigger_btn_mode / trigger_home bypass the recall logic and emit
        btn_mode directly — used by keyboard shortcuts."""
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher.trigger_btn_mode()
        assert fired == [True]   # EventEmitter is synchronous

    def test_trigger_home_aliases_trigger_btn_mode(self, mock_watcher, qapp):
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher.trigger_home()
        assert fired == [True]


# ── Stan połączenia ────────────────────────────────────────────────────────────

class TestConnectionState:
    def test_pad_family_reaches_the_observers(self, mock_watcher, qapp):
        got = []
        mock_watcher.on_connected(lambda evt: got.append(evt.family))
        mock_watcher._take_connection(PadFamily.PLAYSTATION)
        qapp.processEvents()
        assert got == [PadFamily.PLAYSTATION]

    def test_on_connected_delivers_event(self, mock_watcher, qapp):
        got = []
        mock_watcher.on_connected(lambda evt: got.append(evt))
        mock_watcher._on_connected_hop()
        assert len(got) == 1

    def test_on_connected_replays_to_late_subscriber(self, mock_watcher, qapp):
        # A subscriber that registers after the pad already connected (e.g. the
        # controller wired only after onboarding via --provision) still learns the
        # current state via a deferred replay — otherwise the Desktop never
        # surfaces. Mirrors the Linux watcher's on_connected replay.
        mock_watcher._connected = True
        got = []
        mock_watcher.on_connected(lambda evt: got.append(evt))
        assert got == []                 # deferred onto the event loop, not sync
        qapp.processEvents()
        assert len(got) == 1

    def test_on_connected_no_replay_when_disconnected(self, mock_watcher, qapp):
        # No pad connected → a fresh subscriber gets nothing until a real connect.
        got = []
        mock_watcher.on_connected(lambda evt: got.append(evt))
        qapp.processEvents()
        assert got == []

    def test_on_disconnected_delivers_event(self, mock_watcher, qapp):
        got = []
        mock_watcher.on_disconnected(lambda evt: got.append(evt))
        mock_watcher._on_disconnected_hop()
        assert len(got) == 1

    def test_on_btn_mode_delivers_event(self, mock_watcher, qapp):
        got = []
        mock_watcher.on_btn_mode(lambda: got.append(True))
        mock_watcher._on_btn_mode_hop()
        assert got == [True]


# ── refresh / shutdown ────────────────────────────────────────────────────────

class TestLifecycle:
    def test_refresh_forgets_the_held_stick(self, mock_watcher, received, qapp):
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.LEFT_X: 1.0}))
        mock_watcher.refresh()
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.LEFT_X: 1.0}))
        qapp.processEvents()
        assert received == [Event.RIGHT, Event.RIGHT]

    def test_shutdown_stops_thread_and_quits_pygame(self, mock_watcher):
        mock_watcher._thread = MagicMock()
        mock_watcher._thread.is_alive.return_value = True
        with patch("infrastructure.windows.input.gamepad_watcher.pygame.quit") as pg_quit:
            mock_watcher.shutdown()
        mock_watcher._thread.join.assert_called_once_with(timeout=1.0)
        pg_quit.assert_called_once()
        assert mock_watcher._running is False

    def test_shutdown_skips_join_when_thread_not_alive(self, mock_watcher):
        mock_watcher._thread = MagicMock()
        mock_watcher._thread.is_alive.return_value = False
        with patch("infrastructure.windows.input.gamepad_watcher.pygame.quit"):
            mock_watcher.shutdown()
        mock_watcher._thread.join.assert_not_called()
