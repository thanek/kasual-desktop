"""
Testy jednostkowe dla ConfirmDialog.

Testujemy:
  - rejestracja handlera pada
  - nawigacja padem: select (tak/nie), cancel/close, left/right
  - callback najwyżej raz
  - cancel(): zamknięcie bez wywołania callbacków

Widget jest tworzony w trybie offscreen – showFullScreen() nie wymaga
prawdziwego wyświetlacza.
"""

from unittest.mock import MagicMock

from infrastructure.common.qt.overlays.confirm_dialog import ConfirmDialog


def _make_dialog(mock_gamepad, on_confirmed=None, on_cancelled=None):
    return ConfirmDialog(
        question="Czy na pewno?",
        on_confirmed=on_confirmed or (lambda: None),
        on_cancelled=on_cancelled or (lambda: None),
        gamepad=mock_gamepad,
        feedback=MagicMock(),
    )


# ── Rejestracja handlera ───────────────────────────────────────────────────────

class TestHandlerRegistration:
    def test_registers_handler_on_init(self, mock_gamepad):
        dlg = _make_dialog(mock_gamepad)
        assert dlg._handle_pad in mock_gamepad._stack

# ── Pad: select ────────────────────────────────────────────────────────────────

class TestPadSelect:
    def test_select_with_focus_yes_calls_on_confirmed(self, mock_gamepad):
        called = []
        dlg = _make_dialog(mock_gamepad, on_confirmed=lambda: called.append(True))
        assert dlg.confirm_focused is True
        dlg._handle_pad("select")
        assert called == [True]

    def test_select_with_focus_no_calls_on_cancelled(self, mock_gamepad):
        called = []
        dlg = _make_dialog(mock_gamepad, on_cancelled=lambda: called.append(True))
        dlg._handle_pad("right")
        dlg._handle_pad("select")
        assert called == [True]

    def test_select_does_not_call_both_callbacks(self, mock_gamepad):
        confirmed, cancelled = [], []
        dlg = _make_dialog(
            mock_gamepad,
            on_confirmed=lambda: confirmed.append(True),
            on_cancelled=lambda: cancelled.append(True),
        )
        dlg._handle_pad("select")
        assert len(confirmed) + len(cancelled) == 1


# ── Pad: cancel / close ────────────────────────────────────────────────────────

class TestPadCancelClose:
    def test_cancel_calls_on_cancelled(self, mock_gamepad):
        called = []
        dlg = _make_dialog(mock_gamepad, on_cancelled=lambda: called.append(True))
        dlg._handle_pad("cancel")
        assert called == [True]

    def test_actions_calls_on_cancelled(self, mock_gamepad):
        called = []
        dlg = _make_dialog(mock_gamepad, on_cancelled=lambda: called.append(True))
        dlg._handle_pad("actions")
        assert called == [True]

    def test_cancel_does_not_call_on_confirmed(self, mock_gamepad):
        called = []
        dlg = _make_dialog(mock_gamepad, on_confirmed=lambda: called.append(True))
        dlg._handle_pad("cancel")
        assert called == []


# ── Pad: left / right ─────────────────────────────────────────────────────────

class TestPadFocusToggle:
    def test_right_toggles_focus_to_no(self, mock_gamepad):
        dlg = _make_dialog(mock_gamepad)
        assert dlg.confirm_focused is True
        dlg._handle_pad("right")
        assert dlg.confirm_focused is False

    def test_left_toggles_focus_to_no(self, mock_gamepad):
        dlg = _make_dialog(mock_gamepad)
        dlg._handle_pad("left")
        assert dlg.confirm_focused is False

    def test_double_toggle_restores_focus(self, mock_gamepad):
        dlg = _make_dialog(mock_gamepad)
        dlg._handle_pad("left")
        dlg._handle_pad("left")
        assert dlg.confirm_focused is True


# ── Guard podwójnego zamknięcia ────────────────────────────────────────────────

class TestDoubleCloseGuard:
    def test_callback_called_only_once(self, mock_gamepad):
        called = []
        dlg = _make_dialog(mock_gamepad, on_confirmed=lambda: called.append(True))
        dlg._handle_pad("select")
        dlg._handle_pad("select")   # drugi raz – _closed=True → noop
        assert called == [True]

# ── cancel ────────────────────────────────────────────────────────────────

class TestCancel:
    def test_does_not_call_any_callback(self, mock_gamepad):
        confirmed, cancelled = [], []
        dlg = _make_dialog(
            mock_gamepad,
            on_confirmed=lambda: confirmed.append(True),
            on_cancelled=lambda: cancelled.append(True),
        )
        dlg.cancel()
        assert confirmed == [] and cancelled == []

# ── Klik poza kartą ─────────────────────────────────────────────────────────────

class TestOutsideClick:
    def test_outside_click_cancels(self, mock_gamepad):
        cancelled = []
        dlg = _make_dialog(mock_gamepad, on_cancelled=lambda: cancelled.append(True))
        dlg._on_outside_click()
        assert cancelled == [True]
        assert dlg._closed is True
