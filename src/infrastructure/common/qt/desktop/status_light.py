"""The light at the foot of a tile: one droplet that glides while the app starts, stretches into a bar once it runs, and is squeezed back as it closes."""

import math
from dataclasses import dataclass, replace

from PyQt6.QtCore import QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from domain.catalog.app_status import AppStatus
from infrastructure.common.qt.desktop.heartbeat import Heartbeat
from infrastructure.common.qt.ui import effects, styles
from infrastructure.common.qt.ui.effects.effect import ease_out

BAR_H = 8
DOT_H = 22
GLOW = 22
_GLOW_ALPHA = 190
_GLOW_STOPS = 8
_SHARE_OF_WIDTH = 0.7
_BOTTOM_MARGIN = 20
_OUTLINE_PX = 1
ROOM_FROM_BOTTOM = _BOTTOM_MARGIN + BAR_H // 2 + DOT_H // 2
_OUTLINE_DARKER_PERCENT = 110

_CHANGEOVER_S = 0.5
_REST_S = 0.5
_GLIDE_S = 1.6
_BREATH_S = 3.2
_BREATH_DEPTH = 0.14
_STRETCH_AND_BACK_S = 1.6
_PULSE_S = 2.0
_PULSE_DEPTH = 0.18


@dataclass(frozen=True)
class Shape:
    """`place` runs from the left end to the right one, `stretch` from a round dot to the full, thin bar,
    `size` from nothing to the whole light."""
    place: float
    stretch: float
    size: float = 1.0

    def within(self, room: QRectF) -> QRectF:
        width = (DOT_H + (room.width() - DOT_H) * self.stretch) * self.size
        height = (DOT_H + (BAR_H - DOT_H) * self.stretch) * self.size
        left = room.left() + (room.width() - width) * self.place
        return QRectF(left, room.center().y() - height / 2, width, height)

    def shrunk_to_nothing(self) -> "Shape":
        return replace(self, stretch=0.0, size=0.0)


_DOT = Shape(0.5, 0.0)
_BAR = Shape(0.5, 1.0)


def _gliding_dot(seconds: float) -> Shape:
    return Shape((1 + math.sin(2 * math.pi * seconds / _GLIDE_S)) / 2, 0.0)


def _breathing_bar(seconds: float) -> Shape:
    return Shape(0.5, 1 - _BREATH_DEPTH * _there_and_back_after_a_rest(seconds, _BREATH_S))


def _dot_turning_into_a_bar(seconds: float) -> Shape:
    return Shape(0.5, _there_and_back_after_a_rest(seconds, _STRETCH_AND_BACK_S))


def _there_and_back_after_a_rest(seconds: float, period: float) -> float:
    moving_for = max(0.0, seconds % (_REST_S + period) - _REST_S)
    return (1 - math.cos(2 * math.pi * moving_for / period)) / 2


_MOTIONS = {
    AppStatus.STARTING: _gliding_dot,
    AppStatus.RUNNING: _breathing_bar,
    AppStatus.CLOSING: _dot_turning_into_a_bar,
}

_STILL = {
    AppStatus.STARTING: _DOT,
    AppStatus.RUNNING: _BAR,
    AppStatus.CLOSING: _BAR,
}


def _color_of(status: AppStatus) -> QColor:
    colors = styles.colors()
    return styles.qcolor(colors.stopping if status is AppStatus.CLOSING else colors.running)


class StatusLight(QWidget):
    def __init__(self, heartbeat: Heartbeat, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._heartbeat = heartbeat
        self._lit_ground = QRectF()
        self._status = AppStatus.IDLE
        self._tile_focused = False
        self._following = False
        self._changed_at = 0.0
        self._changed_from: tuple[Shape, QColor] | None = None
        self.hide()

    @property
    def status(self) -> AppStatus:
        return self._status

    def show_status(self, status: AppStatus) -> None:
        if status is self._status:
            return
        self._change_over_from_the_current_look()
        self._status = status
        self._follow_the_look()

    def set_tile_focused(self, focused: bool) -> None:
        if focused == self._tile_focused:
            return
        if self._status is AppStatus.RUNNING:
            self._change_over_from_the_current_look()
        self._tile_focused = focused
        self._follow_the_look()

    def _change_over_from_the_current_look(self) -> None:
        self._changed_from = self.look()
        self._changed_at = self._heartbeat.seconds()

    def _follow_the_look(self) -> None:
        lit = self.look() is not None
        self.setVisible(lit)
        self.update()
        self._follow_the_heartbeat(lit and (self._changing_over() or not self._at_rest()))

    def _follow_the_heartbeat(self, wanted: bool) -> None:
        if wanted == self._following:
            return
        self._following = wanted
        if wanted:
            self._heartbeat.follow(self._follow_the_look)
        else:
            self._heartbeat.leave(self._follow_the_look)

    def _at_rest(self) -> bool:
        return self._status is AppStatus.RUNNING and not self._tile_focused

    def _seconds_since_change(self) -> float:
        return self._heartbeat.seconds() - self._changed_at

    def _changing_over(self) -> bool:
        return self._seconds_since_change() < _CHANGEOVER_S

    def fit(self, button: QRect) -> None:
        width = round(button.width() * _SHARE_OF_WIDTH)
        left = button.x() + (button.width() - width) // 2
        middle = button.y() + button.height() - _BOTTOM_MARGIN - BAR_H // 2
        self.setGeometry(left - GLOW, middle - DOT_H // 2 - GLOW, width + 2 * GLOW, DOT_H + 2 * GLOW)
        rim = styles.tile_rim_px()
        self._lit_ground = QRectF(button.translated(-self.pos())).adjusted(rim, rim, -rim, -rim)

    def look(self) -> tuple[Shape, QColor] | None:
        seconds = self._seconds_since_change()
        if not (self._changing_over() and effects.worn().lively):
            return self._settled_look(seconds - _CHANGEOVER_S)
        goal = self._settled_look(0.0)
        start = self._changed_from
        if start is None and goal is None:
            return None
        if start is None:
            start = goal[0].shrunk_to_nothing(), goal[1]
        if goal is None:
            goal = start[0].shrunk_to_nothing(), start[1]
        share = ease_out(seconds / _CHANGEOVER_S)
        return _between(start[0], goal[0], share), _mixed(start[1], goal[1], share)

    def _settled_look(self, seconds: float) -> tuple[Shape, QColor] | None:
        if self._status is AppStatus.IDLE:
            return None
        moving = effects.worn().lively and not self._at_rest()
        color = _color_of(self._status)
        if not moving:
            return _STILL[self._status], color
        return _MOTIONS[self._status](seconds), _pulsing(color, seconds)

    def paintEvent(self, _event) -> None:
        look = self.look()
        if look is None:
            return
        shape, color = look
        light = shape.within(QRectF(self.rect()).adjusted(GLOW, GLOW, -GLOW, -GLOW))
        if light.height() <= _OUTLINE_PX:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._paint_glow(painter, light, color, GLOW * shape.size)
        painter.setPen(QPen(color.darker(_OUTLINE_DARKER_PERCENT), _OUTLINE_PX))
        inset = _OUTLINE_PX / 2
        _paint_pill(painter, light.adjusted(inset, inset, -inset, -inset), color)

    def _paint_glow(self, painter: QPainter, light: QRectF, color: QColor, spread: float) -> None:
        radius = max(0, styles.shapes().tile_radius - styles.tile_rim_px())
        ground = QPainterPath()
        ground.addRoundedRect(self._lit_ground, radius, radius)
        half, reach = light.height() / 2, light.height() / 2 + spread
        middle = light.center().y()
        left, right = light.left() + half, light.right() - half
        fading = _fading(color, half / reach)
        painter.save()
        painter.setClipPath(ground)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for end, outer in ((left, left - reach), (right, right + reach)):
            cap = QRadialGradient(end, middle, reach)
            cap.setStops(fading)
            painter.fillRect(QRectF(min(end, outer), middle - reach, reach, 2 * reach), cap)
        for edge in (middle - reach, middle + reach):
            side = QLinearGradient(0, middle, 0, edge)
            side.setStops(fading)
            painter.fillRect(QRectF(left, min(middle, edge), right - left, reach), side)
        painter.restore()


def _fading(color: QColor, full_until: float) -> list[tuple[float, QColor]]:
    def glow(strength: float) -> QColor:
        return QColor(color.red(), color.green(), color.blue(), round(_GLOW_ALPHA * strength))

    falling = [step / _GLOW_STOPS for step in range(_GLOW_STOPS + 1)]
    return [(0.0, glow(1.0)),
            *((full_until + (1 - full_until) * share, glow((1 - share) ** 2)) for share in falling)]


def _paint_pill(painter: QPainter, pill: QRectF, color: QColor) -> None:
    radius = pill.height() / 2 * styles.shapes().roundness
    painter.setBrush(color)
    painter.drawRoundedRect(pill, radius, radius)


def _pulsing(color: QColor, seconds: float) -> QColor:
    swing = _PULSE_DEPTH * math.sin(2 * math.pi * seconds / _PULSE_S)
    toward = QColor(Qt.GlobalColor.white) if swing > 0 else QColor(Qt.GlobalColor.black)
    return _mixed(color, toward, abs(swing))


def _between(start: Shape, end: Shape, share: float) -> Shape:
    return Shape(start.place + (end.place - start.place) * share,
                 start.stretch + (end.stretch - start.stretch) * share,
                 start.size + (end.size - start.size) * share)


def _mixed(start: QColor, end: QColor, share: float) -> QColor:
    return QColor(*(round(a + (b - a) * share) for a, b in (
        (start.red(), end.red()), (start.green(), end.green()), (start.blue(), end.blue()))))
