"""The MangoHud tab of the Configuration overlay: whether the HUD reaches the games, and what to do when it does not."""

from functools import partial

import qtawesome as qta
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from domain.setup.plan import Readiness, ReadinessReport, StatusLine, StepStatus
from domain.setup.readiness import SetupReadiness
from domain.shared.feedback import Cue
from domain.shared.i18n import translate
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import MARK_SIZE, choice_row, choice_row_label
from infrastructure.common.qt.ui.command_field import command_field
from .settings_groups import SettingsHost
from .settings_rows import Row

_MET_GLYPH = "fa5s.check-circle"
_UNMET_GLYPH = "fa5s.exclamation-circle"
_CHECK_AGAIN_GLYPH = "fa5s.sync-alt"
_DONE_MARK = "✓"
_PENDING_MARK = "○"
_TEXT_PX = 16
_STEP_TITLE_PX = 18
_STEP_INDENT_PX = 28
_PARAGRAPH_SPACING = 14
_STEP_LINE_SPACING = 4


def _wrapped(style: str, text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    label.setStyleSheet(style)
    return label


def _paragraph(text: str) -> QLabel:
    return _wrapped(styles.label(_TEXT_PX), text)


class HudSetupGroup:
    def __init__(self, readiness: SetupReadiness) -> None:
        self._readiness = readiness

    def fill(self, host: SettingsHost, section: object) -> None:
        frame, layout = choice_row()
        self._status_icon = QLabel()
        self._status_icon.setFixedSize(MARK_SIZE, MARK_SIZE)
        self._status_icon.setStyleSheet("background: transparent;")
        self._status_text = QLabel()
        self._status_text.setWordWrap(True)
        self._status_text.setStyleSheet(choice_row_label())
        layout.addWidget(self._status_icon)
        layout.addWidget(self._status_text, 1)
        layout.addWidget(self._check_again_label())
        host.add_row(section, Row(frame, activate=partial(self._check_again, host)))

        self._body = QWidget()
        self._body.setStyleSheet("background: transparent;")
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(0, _PARAGRAPH_SPACING, 0, 0)
        self._body_layout.setSpacing(_PARAGRAPH_SPACING)
        host.add_widget(section, self._body)
        self._show(self._readiness.report())

    @staticmethod
    def _check_again_label() -> QWidget:
        caption_color = styles.colors().text_caption
        icon = QLabel()
        icon.setStyleSheet("background: transparent;")
        icon.setPixmap(qta.icon(_CHECK_AGAIN_GLYPH, color=caption_color).pixmap(MARK_SIZE, MARK_SIZE))
        caption = QLabel(translate("Kasual Desktop", "Check again"))
        caption.setStyleSheet(styles.label(_TEXT_PX, caption_color))
        return _side_by_side(icon, caption)

    def _check_again(self, host: SettingsHost) -> None:
        self._show(self._readiness.report())
        host.feedback.play(Cue.SELECT)

    def _show(self, report: ReadinessReport) -> None:
        self._show_summary(report.statuses[0] if report.statuses else None, report.state)
        _clear(self._body_layout)
        for paragraph in _body_of(report):
            self._body_layout.addWidget(paragraph)
        self._body.setVisible(self._body_layout.count() > 0)

    def _show_summary(self, status: StatusLine | None, state: Readiness) -> None:
        met = state is Readiness.READY
        colors = styles.colors()
        glyph, color = (_MET_GLYPH, colors.running) if met else (_UNMET_GLYPH, colors.text)
        self._status_icon.setPixmap(qta.icon(glyph, color=color).pixmap(MARK_SIZE, MARK_SIZE))
        self._status_text.setText(status.text if status is not None else "")


def _side_by_side(*widgets: QWidget) -> QWidget:
    holder = QWidget()
    holder.setStyleSheet("background: transparent;")
    layout = QHBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    for widget in widgets:
        layout.addWidget(widget)
    return holder


def _body_of(report: ReadinessReport) -> list[QWidget]:
    if report.state is Readiness.READY:
        return [_paragraph(translate(
            "Kasual Desktop",
            "Over a running game, open the Home Menu: its Performance overlay slider "
            "switches the HUD and picks how much it shows."))]
    details = [_paragraph(status.detail) for status in report.statuses
               if status.detail and not status.met]
    if report.state is Readiness.UNSUPPORTED:
        return [*details, _paragraph(report.subject.unsupported)]
    steps = [_step(number, status) for number, status in enumerate(report.steps, start=1)]
    notice = [_paragraph(report.notice)] if report.notice else []
    return [*details, *steps, *notice]


def _step(number: int, status: StepStatus) -> QWidget:
    holder = QWidget()
    holder.setStyleSheet("background: transparent;")
    layout = QVBoxLayout(holder)
    layout.setContentsMargins(_STEP_INDENT_PX, 0, 0, 0)
    layout.setSpacing(_STEP_LINE_SPACING)
    colors = styles.colors()
    mark, color = (_DONE_MARK, colors.running) if status.done else (_PENDING_MARK, colors.accent)
    layout.addWidget(_wrapped(styles.label(_STEP_TITLE_PX, color, weight="bold"),
                              f"{mark}  {number}. {status.step.title}"))
    layout.addWidget(_paragraph(status.step.instruction))
    if status.step.command:
        layout.addWidget(command_field(status.step.command, _wrapped))
    return holder


def _clear(layout: QVBoxLayout) -> None:
    while layout.count():
        widget = layout.takeAt(0).widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
