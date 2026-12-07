"""Centred modal for picking a file with the pad: walk the folders, choose one of the files it accepts."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import qtawesome as qta
from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QImageReader, QKeyEvent
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from domain.input.pad_control import PadControl
from domain.menu.cursor import MenuCursor
from domain.shared.feedback import Cue, Feedback
from domain.shared.i18n import translate
from domain.shared.text import truncate
from infrastructure.common.files.folder_listing import folder_entries
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import (
    MARK_SIZE, choice_row, choice_row_label, style_choice_row,
)
from infrastructure.common.qt.ui.nav_key_map import nav_key_map
from infrastructure.common.qt.ui.picture_preview import PicturePreview
from infrastructure.common.qt.ui.scroll_edges import soften_edges
from infrastructure.common.qt.ui.stick_scroll import SCROLL_EVENTS, scroll_with_stick
from kasual_kit.navigation import Event
from .base_overlay import BaseOverlay

_CARD_WIDTH = 900
_PREVIEW_BOX = QSize(560, 315)
_PREVIEW_GAP = 32
_CARD_HEIGHT = 680
_ROW_SPACING = 8
_GAP_BEFORE_SCROLLBAR = 8
_MAX_NAME_CHARS = 60
_MAX_FOLDER_CHARS = 70
_UP_GLYPH = "fa5s.level-up-alt"
_FOLDER_GLYPH = "fa5s.folder"
_FILE_GLYPH = "fa5s.image"


def is_picture(path: Path) -> bool:
    return path.suffix.lower().lstrip(".") in _readable_picture_suffixes()


def folder_or_home(remembered: str | None) -> Path:
    if remembered is not None and Path(remembered).is_dir():
        return Path(remembered)
    return Path.home()


@cache
def _readable_picture_suffixes() -> frozenset[str]:
    return frozenset(bytes(suffix).decode().lower() for suffix in QImageReader.supportedImageFormats())


@dataclass(frozen=True)
class _Row:
    frame: QFrame
    path: Path
    is_folder: bool
    leads_up: bool = False


class FilePicker(BaseOverlay):
    closed = pyqtSignal()

    def __init__(
        self,
        title: str,
        folder: Path,
        accepts: Callable[[Path], bool],
        on_pick: Callable[[Path], None],
        gamepad: PadControl,
        feedback: Feedback,
        parent: QWidget | None = None,
        dim: bool = True,
        preview: bool = False,
    ) -> None:
        super().__init__(gamepad, self._handle_pad, feedback, parent, dim=dim)
        self._preview = PicturePreview(_PREVIEW_BOX) if preview else None
        self._accepts = accepts
        self._on_pick = on_pick
        self._folder = folder
        self._rows: list[_Row] = []
        self._cursor = MenuCursor(
            count=lambda: len(self._rows),
            render=lambda _index: self._render(),
            on_activate=self._activate,
            on_dismiss=self._close,
            feedback=feedback,
        )
        self._build(title)
        self._open_folder(folder)
        self._feedback.play(Cue.POPUP_OPEN)
        self._show()

    @property
    def folder(self) -> Path:
        return self._folder

    def _build(self, title: str) -> None:
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        with_preview = 0 if self._preview is None else _PREVIEW_BOX.width() + _PREVIEW_GAP
        card = self.build_card(_CARD_WIDTH + with_preview)
        card.setFixedHeight(_CARD_HEIGHT)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(40, 32, 40, 32)
        layout.setSpacing(12)
        heading = QLabel(title)
        heading.setStyleSheet(styles.label(24))
        layout.addWidget(heading)
        self._where = QLabel()
        self._where.setStyleSheet(styles.label(16, styles.colors().text_caption))
        layout.addWidget(self._where)
        self._list = QWidget()
        self._list.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._list)
        self._list_layout.setContentsMargins(0, 0, _GAP_BEFORE_SCROLLBAR, 0)
        self._list_layout.setSpacing(_ROW_SPACING)
        self._page = QScrollArea()
        self._page.setWidget(self._list)
        self._page.setWidgetResizable(True)
        self._page.setFrameShape(QScrollArea.Shape.NoFrame)
        self._page.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._page.setStyleSheet(styles.flat_scrollbar())
        soften_edges(self._page)
        body = QHBoxLayout()
        body.setSpacing(_PREVIEW_GAP)
        body.addWidget(self._page, 1)
        if self._preview is not None:
            body.addWidget(self._preview)
        layout.addLayout(body, 1)
        outer.addWidget(card)

    def _open_folder(self, folder: Path, focus_on: Path | None = None) -> None:
        self._folder = folder
        self._where.setText(_shortened(str(folder)))
        self._clear_rows()
        if folder.parent != folder:
            self._add_row(folder.parent, is_folder=True, label="..", glyph=_UP_GLYPH, leads_up=True)
        for entry in folder_entries(folder, self._accepts):
            self._add_row(entry.path, is_folder=entry.is_folder,
                          label=truncate(entry.path.name, _MAX_NAME_CHARS),
                          glyph=_FOLDER_GLYPH if entry.is_folder else _FILE_GLYPH)
        if not self._rows:
            empty = QLabel(translate("Kasual Desktop", "Nothing to pick here"))
            empty.setStyleSheet(choice_row_label(pickable=False))
            self._list_layout.addWidget(empty)
        self._list_layout.addStretch()
        paths = [row.path for row in self._rows]
        self._cursor.reset(paths.index(focus_on) if focus_on in paths else self._first_entry())

    def _first_entry(self) -> int:
        return next((index for index, row in enumerate(self._rows) if not row.leads_up), 0)

    def _clear_rows(self) -> None:
        self._rows = []
        while (item := self._list_layout.takeAt(0)) is not None:
            if (widget := item.widget()) is not None:
                widget.deleteLater()

    def _add_row(self, path: Path, *, is_folder: bool, label: str, glyph: str,
                 leads_up: bool = False) -> None:
        frame, layout = choice_row()
        icon = QLabel()
        icon.setFixedSize(MARK_SIZE, MARK_SIZE)
        icon.setStyleSheet("background: transparent;")
        icon.setPixmap(qta.icon(glyph, color=styles.colors().text).pixmap(MARK_SIZE, MARK_SIZE))
        name = QLabel(label)
        name.setStyleSheet(choice_row_label())
        layout.addWidget(icon)
        layout.addWidget(name, 1)
        index = len(self._rows)
        frame.mousePressEvent = lambda _event: self._activate_by_pointer(index)
        self._list_layout.addWidget(frame)
        self._rows.append(_Row(frame, path, is_folder, leads_up))

    def _render(self) -> None:
        for index, row in enumerate(self._rows):
            style_choice_row(row.frame, selected=index == self._cursor.index)
        if self._rows:
            self._page.ensureWidgetVisible(
                self._rows[self._cursor.index].frame, 0, self._margin_around_rows())
        self._show_preview()

    def _show_preview(self) -> None:
        if self._preview is None:
            return
        focused = self._rows[self._cursor.index] if self._rows else None
        file_in_focus = None if focused is None or focused.is_folder else focused.path
        if file_in_focus != self._preview.shown:
            self._preview.show_file(file_in_focus)

    def _handle_pad(self, event: str) -> None:
        if event == Event.CANCEL:
            self._go_up()
        elif event == Event.ACTIONS:
            self._close()
        elif event in SCROLL_EVENTS:
            self._scroll_with_stick(event)
        else:
            self._cursor.handle_pad(event)

    def _scroll_with_stick(self, event: str) -> None:
        index = scroll_with_stick(self._page, event, [row.frame for row in self._rows],
                                  self._cursor.index, self._margin_around_rows())
        if index != self._cursor.index:
            self._cursor.hover(index)

    def _margin_around_rows(self) -> int:
        return self._rows[0].frame.sizeHint().height() + _ROW_SPACING if self._rows else 0

    _KEY_MAP = nav_key_map()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        mapped = self._KEY_MAP.get(event.key())
        if mapped is not None:
            self._handle_pad(mapped)

    def _on_outside_click(self) -> None:
        self._close()

    def _activate_by_pointer(self, index: int) -> None:
        self._cursor.hover(index)
        self._activate(index)

    def _activate(self, index: int) -> None:
        if not self._rows:
            return
        row = self._rows[index]
        if row.leads_up:
            self._go_up()
        elif not row.is_folder:
            self._pick(row.path)
        else:
            self._feedback.play(Cue.SELECT)
            self._open_folder(row.path)

    def _go_up(self) -> None:
        at_the_root = self._folder.parent == self._folder
        if at_the_root:
            self._close()
            return
        self._feedback.play(Cue.SELECT)
        self._open_folder(self._folder.parent, focus_on=self._folder)

    def _pick(self, path: Path) -> None:
        if self._dismiss(sound=Cue.SELECT):
            self.closed.emit()
            self._on_pick(path)

    def _close(self) -> None:
        if self._dismiss(sound=Cue.POPUP_CLOSE):
            self.closed.emit()


def _shortened(folder: str) -> str:
    if len(folder) <= _MAX_FOLDER_CHARS:
        return folder
    return "…" + folder[-(_MAX_FOLDER_CHARS - 1):]
