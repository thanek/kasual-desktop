"""A whole panel swelling onto the screen or shrinking off it, along with its shadow and its pane of glass."""

from collections.abc import Callable
from dataclasses import dataclass, replace

from PyQt6 import sip
from PyQt6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, QVariantAnimation
from PyQt6.QtGui import QPainter, QPixmap, QTransform
from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QGraphicsEffect, QWidget

from infrastructure.common.qt.ui import glass
from infrastructure.common.qt.ui.effects.cast_shadow import CastShadow
from infrastructure.common.qt.ui.effects.shadow_plate import ShadowPlate

_ROOM_FOR_OVERSHOOT = 0.08
_GLASS_SHOWS_FROM_OPACITY = 0.5


@dataclass(frozen=True)
class Pose:
    width: float = 1.0
    height: float = 1.0
    opacity: float = 1.0


AT_REST = Pose()
Motion = Callable[[float], Pose]

_leaving: "set[Sway]" = set()


def sway_of(panel: QWidget) -> "Sway | None":
    effect = panel.graphicsEffect()
    return effect if isinstance(effect, Sway) else None


def pane_in_motion(pane: glass.Pane | None, panel: QWidget) -> glass.Pane | None:
    sway = sway_of(panel)
    if pane is None or sway is None:
        return pane
    if sway.pose.opacity < _GLASS_SHOWS_FROM_OPACITY:
        return None
    return replace(pane, rect=sway.area_of(pane.rect))


def bring_in(panel: QWidget, origin: QPointF, motion: Motion, duration_ms: int) -> None:
    sway = sway_of(panel) or Sway(panel, origin)
    sway.enter(motion, duration_ms)


def send_off(panel: QWidget, origin: QPointF, shrink: Callable[[float], float], duration_ms: int,
             gone: Callable[[], None]) -> None:
    if not panel.isVisible():
        gone()
        return
    sway = sway_of(panel) or Sway(panel, origin)
    sway.leave(_shrinking_away(sway.pose, shrink), duration_ms, gone)


class Sway(QGraphicsEffect):
    def __init__(self, panel: QWidget, origin: QPointF) -> None:
        worn_already = panel.graphicsEffect()
        shadow = CastShadow(worn_already) if isinstance(worn_already, QGraphicsDropShadowEffect) else None
        super().__init__(panel)
        self._panel = panel
        self._origin = origin
        self._shadow = shadow
        self._plate = ShadowPlate(panel, shadow) if shadow is not None else None
        self.pose = AT_REST
        self._motion: Motion = lambda _progress: AT_REST
        self._gone: Callable[[], None] | None = None
        self._animation = QVariantAnimation(self)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.valueChanged.connect(self._move)
        self._animation.finished.connect(self._settle)
        self._start_once_seen = QTimer(self)
        self._start_once_seen.setSingleShot(True)
        self._start_once_seen.timeout.connect(self._animation.start)
        self._awaits_first_frame = False
        panel.setGraphicsEffect(self)

    def enter(self, motion: Motion, duration_ms: int) -> None:
        self._set_in_motion()
        self._motion = motion
        self._animation.setDuration(duration_ms)
        self._awaits_first_frame = True
        self._move(0.0)

    def leave(self, motion: Motion, duration_ms: int, gone: Callable[[], None]) -> None:
        _leaving.difference_update([each for each in _leaving if sip.isdeleted(each)])
        _leaving.add(self)
        self._gone = gone
        self._awaits_first_frame = False
        self._start_once_seen.stop()
        self._animation.stop()
        self._set_in_motion()
        self._motion = motion
        self._animation.setDuration(duration_ms)
        self._animation.start()

    def area_of(self, rect: QRect) -> QRect:
        return self._transform(QRectF(rect)).mapRect(QRectF(rect)).toRect()

    def boundingRectFor(self, source: QRectF) -> QRectF:
        aside, above = source.width() * _ROOM_FOR_OVERSHOOT, source.height() * _ROOM_FOR_OVERSHOOT
        shadow = self._shadow.reach if self._shadow is not None else 0.0
        return source.adjusted(-aside - shadow, -above - shadow, aside + shadow, above + shadow)

    def draw(self, painter: QPainter) -> None:
        if self._awaits_first_frame:
            self._awaits_first_frame = False
            self._start_once_seen.start(0)
        picture = self._picture()
        if picture.isNull() or self.pose.opacity <= 0:
            return
        painter.save()
        painter.setOpacity(painter.opacity() * self.pose.opacity)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setTransform(self._transform(QRectF(QPointF(), picture.deviceIndependentSize())), combine=True)
        if self._shadow is not None:
            self._shadow.paint(painter, self._panel.size(), lambda: picture)
        painter.drawPixmap(QPointF(), picture)
        painter.restore()

    def _picture(self) -> QPixmap:
        picture, _offset = self.sourcePixmap(Qt.CoordinateSystem.LogicalCoordinates,
                                             QGraphicsEffect.PixmapPadMode.NoPad)
        return picture

    def _set_in_motion(self) -> None:
        if self._plate is not None:
            self._plate.hide()
        self.setEnabled(True)

    def _transform(self, area: QRectF) -> QTransform:
        x = area.left() + area.width() * self._origin.x()
        y = area.top() + area.height() * self._origin.y()
        return QTransform().translate(x, y).scale(self.pose.width, self.pose.height).translate(-x, -y)

    def _move(self, progress: float) -> None:
        self.pose = self._motion(progress)
        self.update()
        glass.refresh(self._panel.window())

    def _settle(self) -> None:
        gone, self._gone = self._gone, None
        if gone is not None:
            _leaving.discard(self)
            gone()
        else:
            self._come_to_rest()

    def _come_to_rest(self) -> None:
        self.setEnabled(False)
        if self._plate is not None:
            self._plate.show_under_panel()


def _shrinking_away(start: Pose, shrink: Callable[[float], float]) -> Motion:
    def pose(progress: float) -> Pose:
        scale = shrink(progress)
        return Pose(start.width * scale, start.height * scale, start.opacity * (1 - progress ** 2))
    return pose
