from collections.abc import Callable

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from domain.provisioning.candidate import CandidateApp
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.scroll_edges import soften_edges
from infrastructure.common.qt.ui.target_screen import target_screen
from infrastructure.common.qt.ui.toggle_row import ROW_HEIGHT, ToggleRow

ROW_SPACING = 8
_ROW_ICON_PX = 36
_MAX_LIST_SHARE_OF_SCREEN = 0.55
_MAX_LIST_HEIGHT_WITHOUT_SCREEN = 560


def app_row(candidate: CandidateApp, is_on: Callable[[], bool], flip: Callable[[], None]) -> ToggleRow:
    row = ToggleRow(f"  {candidate.app.name}", is_on=is_on, flip=flip)
    icon = candidate_icon(candidate)
    if icon is not None:
        row.setIcon(icon)
        row.setIconSize(_row_icon_size(icon))
    return row


def _row_icon_size(icon: QIcon) -> QSize:
    from infrastructure.common.qt.icons import WIDE_ARTWORK_ASPECT, aspect_ratio
    aspect = aspect_ratio(icon)
    if aspect < WIDE_ARTWORK_ASPECT:
        return QSize(_ROW_ICON_PX, _ROW_ICON_PX)
    return QSize(round(_ROW_ICON_PX * aspect), _ROW_ICON_PX)


def candidate_icon(candidate: CandidateApp) -> QIcon | None:
    from infrastructure.common.qt.icons import resolve_app_icon
    return resolve_app_icon(candidate.app)


def list_scroll() -> tuple[QScrollArea, QVBoxLayout]:
    rows = QWidget()
    rows.setStyleSheet("background: transparent;")
    layout = QVBoxLayout(rows)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(ROW_SPACING)
    scroll = QScrollArea()
    scroll.setWidget(rows)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll.viewport().setStyleSheet("background: transparent;")
    scroll.setStyleSheet(styles.flat_scrollbar())
    soften_edges(scroll)
    return scroll, layout


def fit_list_height(scroll: QScrollArea, content_height: int) -> None:
    screen = target_screen()
    cap = (int(screen.availableGeometry().height() * _MAX_LIST_SHARE_OF_SCREEN)
           if screen else _MAX_LIST_HEIGHT_WITHOUT_SCREEN)
    scroll.setFixedHeight(min(content_height, cap))


def rows_height(count: int) -> int:
    count = max(1, count)
    return count * ROW_HEIGHT + (count - 1) * ROW_SPACING
