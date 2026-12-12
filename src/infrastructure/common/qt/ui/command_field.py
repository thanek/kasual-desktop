"""A shell command shown for the user to run, with a button that copies it to the clipboard."""

from collections.abc import Callable

import qtawesome
from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QWidget

from domain.shared.i18n import translate
from infrastructure.common.qt.ui import styles
from kasual_kit.corners import concentric

_COPIED_FEEDBACK_MS = 1500
_COPY_ICON = "fa5s.copy"
_COPIED_ICON = "fa5s.check-circle"
_COPY_ICON_BOX = 40
_COPY_INSET_PX = 6
_COPY_ICON_PX = 20


def command_field(command: str, wrapped: Callable[[str, str], QLabel]) -> QWidget:
    field = QWidget()
    field.setStyleSheet(
        f"background-color: {styles.colors().backdrop}; border-radius: {styles.shapes().row_radius}px;")
    row = QHBoxLayout(field)
    row.setContentsMargins(14, _COPY_INSET_PX, _COPY_INSET_PX, _COPY_INSET_PX)
    row.setSpacing(8)
    row.addWidget(_command_label(command, wrapped), stretch=1)
    row.addWidget(_copy_button(command))
    return field


def _command_label(command: str, wrapped: Callable[[str, str], QLabel]) -> QLabel:
    label = wrapped(
        f"font-family: monospace; font-size: 16px; color: {styles.colors().accent};"
        " background: transparent;",
        command,
    )
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    label.setCursor(Qt.CursorShape.IBeamCursor)
    return label


def _copy_button(command: str) -> QPushButton:
    copy = QPushButton()
    copy.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    copy.setCursor(Qt.CursorShape.PointingHandCursor)
    copy.setFixedSize(_COPY_ICON_BOX, _COPY_ICON_BOX)
    copy.setIconSize(QSize(_COPY_ICON_PX, _COPY_ICON_PX))
    copy.setToolTip(translate("Kasual Desktop", "Copy to clipboard"))
    copy.setStyleSheet(
        "QPushButton { background: transparent; border: none; }"
        f"QPushButton:hover {{ background-color: {styles.colors().surface_hi};"
        f" border-radius: {concentric(styles.shapes().row_radius, _COPY_INSET_PX)}px; }}"
        + styles.tooltip()
    )
    _show_copy_idle(copy)
    copy.clicked.connect(lambda _checked=False: _copy(command, copy))
    return copy


def _show_copy_idle(button: QPushButton) -> None:
    button.setIcon(qtawesome.icon(_COPY_ICON, color=styles.colors().accent))
    button.setProperty("copied", False)


def _copy(command: str, button: QPushButton) -> None:
    clipboard = QApplication.clipboard()
    if clipboard is not None:
        clipboard.setText(command)
    button.setIcon(qtawesome.icon(_COPIED_ICON, color=styles.colors().running))
    button.setProperty("copied", True)
    _show_idle_again_later(button)


def _show_idle_again_later(button: QPushButton) -> None:
    timer = QTimer(button)
    timer.setSingleShot(True)
    timer.timeout.connect(lambda: _show_copy_idle(button))
    timer.start(_COPIED_FEEDBACK_MS)
