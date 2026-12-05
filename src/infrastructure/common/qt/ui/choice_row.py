"""A row of a pick-one list: its frame, its label and how it looks while the cursor is on it."""

from PyQt6.QtWidgets import QFrame, QHBoxLayout

from infrastructure.common.qt.ui import styles

MARK_SIZE = 18
_FONT_PX = 18
_OBJECT_NAME = "choicerow"


def choice_row() -> tuple[QFrame, QHBoxLayout]:
    frame = QFrame()
    return frame, lay_out_as_choice_row(frame)


def lay_out_as_choice_row(frame: QFrame) -> QHBoxLayout:
    frame.setObjectName(_OBJECT_NAME)
    style_choice_row(frame, selected=False)
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(16, 10, 16, 10)
    layout.setSpacing(12)
    return layout


def style_choice_row(frame: QFrame, *, selected: bool) -> None:
    colors = styles.colors()
    background, border = ((colors.button, colors.accent) if selected
                          else (colors.menu_item, colors.menu_item_rim))
    radius = styles.shapes().row_radius
    frame.setStyleSheet(
        f"#{_OBJECT_NAME} {{ background-color: {background};"
        f" border-radius: {radius}px; border: 2px solid {border}; }}"
    )
    styles.light_rim(frame, radius, lit=not selected)


def choice_row_label(*, pickable: bool = True) -> str:
    colors = styles.colors()
    return styles.label(_FONT_PX, colors.text if pickable else colors.text_unavailable)
