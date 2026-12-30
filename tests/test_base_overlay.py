"""Testy dla BaseOverlay: sposób zajmowania ekranu zależny od kompozytora."""

from unittest.mock import MagicMock, patch

import pytest

from infrastructure.common.qt.ui import screen_cover, top_surface
from infrastructure.common.qt.overlays.base_overlay import BaseOverlay


@pytest.fixture
def overlay(mock_gamepad, qapp):
    return BaseOverlay(mock_gamepad, lambda _: None, MagicMock())


def _fullscreen_loses_translucency(loses):
    return patch.object(top_surface.in_use(), "fullscreen_loses_translucency", loses)


class TestScreenCover:
    def test_goes_fullscreen_where_fullscreen_keeps_its_alpha(self, overlay):
        with _fullscreen_loses_translucency(False), \
             patch.object(BaseOverlay, "showFullScreen") as fullscreen:
            overlay._show()
        fullscreen.assert_called_once()

    def test_stays_an_ordinary_window_where_fullscreen_drops_the_alpha(self, overlay):
        with _fullscreen_loses_translucency(True), \
             patch.object(BaseOverlay, "showFullScreen") as fullscreen:
            overlay._show()
        fullscreen.assert_not_called()
        assert overlay.isVisible()

    def test_screen_sized_backdrop_is_fixed_so_it_is_never_maximized(self, overlay):
        from PyQt6.QtGui import QGuiApplication
        size = QGuiApplication.primaryScreen().geometry().size()
        with _fullscreen_loses_translucency(True):
            overlay._show()
        assert overlay.minimumSize() == size
        assert overlay.maximumSize() == size

    def test_fills_the_screen_it_is_carried_to(self, overlay, qtbot):
        from PyQt6.QtCore import QSize
        with _fullscreen_loses_translucency(True):
            overlay._show()
            with patch.object(screen_cover, "target_size_at_scale", return_value=QSize(640, 360)):
                overlay.windowHandle().screenChanged.emit(overlay.screen())
                qtbot.waitUntil(lambda: overlay.size() == QSize(640, 360))

    def test_grows_back_to_the_full_height_when_squeezed_into_the_work_area(self, overlay, qtbot):
        from PyQt6.QtCore import QSize
        with _fullscreen_loses_translucency(True):
            overlay._show()
            full = overlay.size()
            overlay.setFixedSize(QSize(full.width(), full.height() - 120))
            qtbot.waitUntil(lambda: overlay.size() == full)

    def test_stays_fullscreen_on_another_screen_where_fullscreen_keeps_its_alpha(self, overlay, qtbot):
        with _fullscreen_loses_translucency(False):
            overlay._show()
            overlay.windowHandle().screenChanged.emit(overlay.screen())
            qtbot.wait(20)
        assert overlay.isFullScreen()
        assert overlay.minimumSize() != overlay.maximumSize()


def _press(widget, pos):
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QMouseEvent
    from PyQt6.QtWidgets import QApplication
    target = widget.childAt(pos) or widget
    event = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(target.mapFrom(widget, pos)),
                        QPointF(target.mapToGlobal(target.mapFrom(widget, pos))),
                        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                        Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(target, event)


class TestOverlayAbove:
    @pytest.fixture
    def below(self, mock_gamepad, qapp):
        from PyQt6.QtCore import QPoint
        from PyQt6.QtWidgets import QWidget
        overlay = BaseOverlay(mock_gamepad, lambda _: None, MagicMock())
        overlay.resize(400, 300)
        overlay.button = QWidget(overlay)
        overlay.button.setGeometry(100, 100, 50, 50)
        overlay.presses = []
        overlay.button.mousePressEvent = lambda _event: overlay.presses.append(1)
        overlay.button_at = QPoint(120, 120)
        return overlay

    @pytest.fixture
    def above(self, mock_gamepad, qapp):
        return BaseOverlay(mock_gamepad, lambda _: None, MagicMock())

    def test_pointer_does_not_reach_what_lies_under_an_open_overlay(self, below, above):
        below.open_above(above)
        _press(below, below.button_at)
        assert below.presses == []

    def test_pointer_comes_back_once_the_overlay_above_is_dismissed(self, below, above, qapp):
        from PyQt6.QtCore import QCoreApplication, QEvent
        below.open_above(above)
        above._dismiss()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
        _press(below, below.button_at)
        assert below.presses == [1]

    def test_pointer_comes_back_once_the_overlay_above_is_cancelled(self, below, above, qapp):
        from PyQt6.QtCore import QCoreApplication, QEvent
        below.open_above(above)
        above.cancel()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
        _press(below, below.button_at)
        assert below.presses == [1]


@pytest.mark.parametrize("follows", [True, False])
def test_it_takes_the_keyboard_unasked_only_where_the_pad_follows_the_focus(qapp, follows):
    overlay = BaseOverlay(MagicMock(), lambda _: None, MagicMock())
    with patch.object(top_surface.in_use(), "pad_follows_focus", follows), \
         patch.object(top_surface.in_use(), "take_keyboard") as take:
        overlay._show()
    assert take.call_count == int(follows)


class TestClosing:
    @pytest.fixture
    def shown(self, mock_gamepad, overlay):
        overlay.departures = []
        overlay.gone.connect(lambda: overlay.departures.append(1))
        overlay._show()
        assert overlay._handler in mock_gamepad._stack
        return overlay

    @pytest.mark.parametrize("close", [BaseOverlay._dismiss, BaseOverlay.cancel])
    def test_closing_gives_the_pad_back(self, shown, mock_gamepad, close):
        close(shown)
        assert shown._closed is True
        assert shown._handler not in mock_gamepad._stack

    @pytest.mark.parametrize("close", [BaseOverlay._dismiss, BaseOverlay.cancel])
    def test_closing_again_changes_nothing(self, shown, close):
        close(shown)
        close(shown)
        assert shown.departures == [1]

    def test_only_the_first_dismissal_counts(self, shown):
        assert shown._dismiss() is True
        assert shown._dismiss() is False
