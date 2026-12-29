"""The face of the [＋] tile, which pulses and spins its plus while the picker is on its way."""

import math

from PyQt6.QtCore import QEasingCurve, QRect, QRectF, Qt, QVariantAnimation
from PyQt6.QtGui import QIcon, QPainter
from PyQt6.QtWidgets import QStyle, QStyleOptionToolButton, QStylePainter, QToolButton

from infrastructure.common.qt.ui import styles

_CYCLE_MS = 1600
_SPIN_SHARE_OF_CYCLE = 0.65
_BRIGHTEST_ALPHA = 90
_SPIN_CURVE = QEasingCurve(QEasingCurve.Type.InOutCubic)


class AddButton(QToolButton):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._cycle = QVariantAnimation(self)
        self._cycle.setStartValue(0.0)
        self._cycle.setEndValue(1.0)
        self._cycle.setDuration(_CYCLE_MS)
        self._cycle.setLoopCount(-1)
        self._cycle.valueChanged.connect(self._show_progress)
        self._progress = 0.0

    @property
    def is_busy(self) -> bool:
        return self._cycle.state() == QVariantAnimation.State.Running

    def set_busy(self, busy: bool) -> None:
        if busy == self.is_busy:
            return
        if busy:
            self._cycle.start()
        else:
            self._cycle.stop()
            self._show_progress(0.0)

    def paintEvent(self, event) -> None:
        self._paint_panel()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self._paint_glow(painter)
        self._paint_plus(painter)

    def _show_progress(self, progress: float) -> None:
        self._progress = progress
        self.update()

    def _paint_panel(self) -> None:
        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        option.icon = QIcon()
        QStylePainter(self).drawComplexControl(QStyle.ComplexControl.CC_ToolButton, option)

    def _paint_glow(self, painter: QPainter) -> None:
        brightness = math.sin(math.pi * self._progress) ** 2
        if not brightness:
            return
        radius = styles.shapes().tile_radius
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(styles.qcolor(styles.colors().accent, round(_BRIGHTEST_ALPHA * brightness)))
        painter.drawRoundedRect(QRectF(self.rect()), radius, radius)

    def _paint_plus(self, painter: QPainter) -> None:
        size = self.iconSize()
        painter.translate(self.rect().toRectF().center())
        painter.rotate(self._plus_angle())
        self.icon().paint(painter, QRect(-size.width() // 2, -size.height() // 2, size.width(), size.height()))

    def _plus_angle(self) -> float:
        return 360 * _SPIN_CURVE.valueForProgress(min(1.0, self._progress / _SPIN_SHARE_OF_CYCLE))
