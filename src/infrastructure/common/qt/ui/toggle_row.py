from collections.abc import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QPushButton, QSizePolicy

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch

ROW_HEIGHT = 62
APP_FONT_PX = 24
_TOGGLE_MARGIN_CLEARING_SCROLLBAR = 36


class ToggleRow(QPushButton):
    def __init__(
        self,
        text: str,
        is_on: Callable[[], bool],
        flip: Callable[[], None],
        font_px: int = APP_FONT_PX,
        toggle_margin_px: int = _TOGGLE_MARGIN_CLEARING_SCROLLBAR,
    ) -> None:
        super().__init__(text)
        self._is_on = is_on
        self._flip = flip
        self._font_px = font_px
        self._toggle_margin_px = toggle_margin_px
        self.toggle = ToggleSwitch(self)
        self.toggle.set_on(is_on(), animate=False)
        self.setMinimumHeight(ROW_HEIGHT)
        self._let_long_text_clip_instead_of_widening_the_card()
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def flip(self) -> None:
        self._flip()
        self.toggle.set_on(self._is_on())

    def set_selected(self, selected: bool) -> None:
        styles.style_menu_item(self, styles.shapes().row_radius, selected=selected, font_px=self._font_px)

    def _let_long_text_clip_instead_of_widening_the_card(self) -> None:
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        x = self.width() - self.toggle.width() - self._toggle_margin_px
        y = (self.height() - self.toggle.height()) // 2
        self.toggle.move(x, y)
