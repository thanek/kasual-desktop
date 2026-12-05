from collections.abc import Callable
from functools import partial

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout

from domain.input.pad_control import PadControl
from domain.menu.cursor import MenuCursor
from domain.provisioning.add_apps import AppOffer
from domain.provisioning.candidate import CandidateApp
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.hover import bind_hover
from infrastructure.common.qt.ui.layer_shell import Keyboard
from infrastructure.common.qt.ui.nav_key_map import nav_key_map
from infrastructure.common.qt.ui.stick_scroll import SCROLL_EVENTS, scroll_with_stick
from infrastructure.common.qt.ui.toggle_row import ToggleRow
from kasual_kit.navigation import Event
from .app_list import ROW_SPACING, app_row, fit_list_height, list_scroll, rows_height
from .base_overlay import BaseOverlay

_CARD_WIDTH = 640
_CAPTION_PX = 16
_CAPTION_HEIGHT = 28
_SPACE_AROUND_SEPARATOR = 10
_MARGIN_AROUND_ROWS = 50


class AddAppOverlay(BaseOverlay):
    _KEY_MAP = {
        **nav_key_map(),
        Qt.Key.Key_Space:        Event.SELECT,
        Qt.Key.Key_BracketLeft:  Event.SECTION_PREV,
        Qt.Key.Key_BracketRight: Event.SECTION_NEXT,
    }

    def __init__(self, gamepad: PadControl, feedback: Feedback, offer: AppOffer,
                 is_on: Callable[[CandidateApp], bool],
                 flip: Callable[[CandidateApp], None],
                 on_close: Callable[[], None]) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, keyboard=Keyboard.ON_DEMAND)
        self._on_close = on_close
        self._rows: list[ToggleRow] = []
        self._group_starts: list[int] = []
        self._cursor = MenuCursor(
            count=lambda: len(self._rows),
            render=self._render,
            on_activate=self._toggle,
            on_dismiss=self._close,
            feedback=feedback,
        )

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card = self.build_card(_CARD_WIDTH)
        card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(ROW_SPACING)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self._title())
        self._scroll, rows = list_scroll()
        layout.addWidget(self._scroll)
        outer.addWidget(card)

        groups = [(self.tr("Recommended"), offer.recommended), (self.tr("Others"), offer.others)]
        for caption, candidates in groups:
            if candidates:
                self._add_group(rows, caption, candidates, is_on, flip)
        fit_list_height(self._scroll, self._list_height())
        self._cursor.reset(0)
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    @staticmethod
    def _title() -> QLabel:
        title = QLabel(translate("Desktop", "Add app"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setWordWrap(True)
        title.setStyleSheet(
            f"font-size: 28px; color: {styles.colors().accent}; font-weight: bold;"
            " background: transparent; padding-bottom: 8px;"
        )
        return title

    def _add_group(self, rows: QVBoxLayout, caption: str, candidates: list[CandidateApp],
                   is_on: Callable[[CandidateApp], bool],
                   flip: Callable[[CandidateApp], None]) -> None:
        if self._group_starts:
            rows.addSpacing(_SPACE_AROUND_SEPARATOR)
            rows.addWidget(styles.separator())
            rows.addSpacing(_SPACE_AROUND_SEPARATOR)
        label = QLabel(caption)
        label.setFixedHeight(_CAPTION_HEIGHT)
        label.setStyleSheet(styles.label(_CAPTION_PX, styles.colors().text_caption))
        rows.addWidget(label)
        self._group_starts.append(len(self._rows))
        for candidate in candidates:
            row = app_row(candidate, is_on=partial(is_on, candidate), flip=partial(flip, candidate))
            index = len(self._rows)
            row.clicked.connect(partial(self._row_clicked, index))
            bind_hover(row, partial(self._cursor.hover, index))
            rows.addWidget(row)
            self._rows.append(row)

    def _list_height(self) -> int:
        groups = len(self._group_starts)
        separators = (groups - 1) * (2 * _SPACE_AROUND_SEPARATOR + 1 + 2 * ROW_SPACING)
        captions = groups * (_CAPTION_HEIGHT + ROW_SPACING)
        return rows_height(len(self._rows)) + separators + captions

    def _handle_pad(self, event: str) -> None:
        if event == Event.SECTION_NEXT:
            self._jump_to_group(+1)
        elif event == Event.SECTION_PREV:
            self._jump_to_group(-1)
        elif event in SCROLL_EVENTS:
            self._scroll_with_stick(event)
        else:
            self._cursor.handle_pad(event)

    def _scroll_with_stick(self, event: str) -> None:
        index = scroll_with_stick(self._scroll, event, self._rows, self._cursor.index,
                                  _MARGIN_AROUND_ROWS)
        if index != self._cursor.index:
            self._cursor.hover(index)

    def _jump_to_group(self, delta: int) -> None:
        current = max(g for g, start in enumerate(self._group_starts) if start <= self._cursor.index)
        target = min(max(current + delta, 0), len(self._group_starts) - 1)
        self._cursor.hover(self._group_starts[target])

    def keyPressEvent(self, event: QKeyEvent) -> None:
        mapped = self._KEY_MAP.get(event.key())
        if mapped is not None:
            self._handle_pad(mapped)

    def _row_clicked(self, index: int) -> None:
        self._cursor.hover(index)
        self._toggle(index)

    def _toggle(self, index: int) -> None:
        if index < len(self._rows):
            self._rows[index].flip()
            self._feedback.play(Cue.SELECT)

    def _close(self) -> None:
        if self._dismiss(sound=Cue.EXIT):
            self._on_close()

    def _on_outside_click(self) -> None:
        self._close()

    def _render(self, index: int) -> None:
        for i, row in enumerate(self._rows):
            row.set_selected(i == index)
        if index < len(self._rows):
            self._scroll.ensureWidgetVisible(self._rows[index], 0, _MARGIN_AROUND_ROWS)
