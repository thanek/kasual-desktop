"""An animated on/off switch that only shows the state its caller sets."""

from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, pyqtProperty
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QAbstractButton

from infrastructure.common.qt.ui import styles

_KNOB_INSET = 3
_ANIM_MS    = 220


class ToggleSwitch(QAbstractButton):
    def __init__(self, parent=None, width: int = 64, height: int = 30) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.resize(width, height)

        self._circle_position = float(_KNOB_INSET)

        self._anim = QPropertyAnimation(self, b"circle_position")
        self._anim.setDuration(_ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def set_on(self, on: bool, *, animate: bool = True) -> None:
        self.setChecked(on)
        target = self._knob_left_when_on() if on else float(_KNOB_INSET)
        if animate:
            self._anim.stop()
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self.circle_position = target

    def _knob_left_when_on(self) -> float:
        return float(self.width() - self.height() + _KNOB_INSET)

    @pyqtProperty(float)
    def circle_position(self) -> float:
        return self._circle_position

    @circle_position.setter
    def circle_position(self, pos: float) -> None:
        self._circle_position = pos
        self.update()

    def paintEvent(self, _event) -> None:
        colors = styles.colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        radius = styles.rounded(self.height() / 2)
        painter.setBrush(styles.qcolor(colors.toggle_on if self.isChecked() else colors.track))
        painter.drawRoundedRect(0, 0, self.width(), self.height(), radius, radius)

        painter.setBrush(styles.qcolor(colors.text))
        knob = self.height() - 2 * _KNOB_INSET
        knob_radius = styles.rounded(knob / 2)
        painter.drawRoundedRect(int(self._circle_position), _KNOB_INSET, knob, knob,
                                knob_radius, knob_radius)
