"""A row of a pick-one list: its frame, its label and how it looks while the cursor is on it."""

from PyQt6.QtWidgets import QFrame, QHBoxLayout

from infrastructure.common.qt.ui import styles

MARK_SIZE = 18
_FONT_PX = 18
_OBJECT_NAME = "choicerow"
CHOICE_ROW_SIDE_MARGIN_PX = 16


def choice_row() -> tuple[QFrame, QHBoxLayout]:
    frame = QFrame()
    return frame, lay_out_as_choice_row(frame)


def lay_out_as_choice_row(frame: QFrame) -> QHBoxLayout:
    frame.setObjectName(_OBJECT_NAME)
    style_choice_row(frame, selected=False)
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(CHOICE_ROW_SIDE_MARGIN_PX, 10, CHOICE_ROW_SIDE_MARGIN_PX, 10)
    layout.setSpacing(12)
    return layout


def style_choice_row(frame: QFrame, *, selected: bool, quiet: bool = False,
                     marked: bool = False) -> None:
    colors = styles.colors()
    if selected:
        background, border = colors.button, colors.accent
    elif marked:
        background, border = colors.button, "transparent"
    elif quiet:
        background, border = "transparent", "transparent"
    else:
        background, border = colors.menu_item, colors.menu_item_rim
    radius = styles.shapes().row_radius
    frame.setStyleSheet(
        f"#{_OBJECT_NAME} {{ background-color: {background};"
        f" border-radius: {radius}px; border: 2px solid {border}; }}"
        + (f"#{_OBJECT_NAME}:hover {{ background-color: {colors.surface_hi}; }}" if quiet else "")
    )
    styles.light_rim(frame, radius, lit=not (selected or quiet or marked))


def choice_row_label(*, pickable: bool = True) -> str:
    colors = styles.colors()
    return styles.label(_FONT_PX, colors.text if pickable else colors.text_unavailable)
