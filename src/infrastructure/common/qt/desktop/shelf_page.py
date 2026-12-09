"""The Desktop's vertically scrolling page: the favorites row, then the library shelves."""

from PyQt6.QtCore import QAbstractAnimation, QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer
from PyQt6.QtWidgets import QScrollArea, QVBoxLayout, QWidget

from domain.navigation.bar_views import PageSpot
from domain.shared.i18n import translate
from infrastructure.common.qt.overlays.home_header import HEADER_H
from .app_tile import TILE_SEL_W
from .library_shelves import LibraryShelves, ShelfTitle
from .tile_bar import TileBar

_SIDE_MARGIN = 48
_ABOVE_THE_FOCUS = HEADER_H + 72
_BELOW_THE_FOCUS = HEADER_H + 24
_SCROLL_ANIM_MS = 260
_STICK_STEP_PX = 72
_STICK_GLIDE_MS = 160


class ShelfPage(QScrollArea):
    def __init__(self, tilebar: TileBar, shelves: LibraryShelves, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tilebar = tilebar
        self._shelves = shelves
        self._scroll_anim: QPropertyAnimation | None = None
        self._stick_anim: QPropertyAnimation | None = None
        self._stick_target = 0
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        self._content = QVBoxLayout(content)
        self._content.setContentsMargins(0, 0, 0, 0)
        self._content.setSpacing(0)
        self._favorites_title = ShelfTitle(translate("Desktop", "Favorites"))
        self._content.addWidget(self._favorites_title)
        self._content.addWidget(tilebar)
        self._content.addWidget(shelves)
        self._content.addStretch(1)
        self.setWidget(content)

        tilebar.focus_changed.connect(self._on_favorites_focus)
        shelves.cursor_shown.connect(lambda tile: QTimer.singleShot(0, lambda: self._bring_into_view(tile)))
        self.sync_shelves()

    def sync_shelves(self, titles_shown: bool = True) -> None:
        self._favorites_title.setVisible(titles_shown)
        self._shelves.show_titles(titles_shown)
        self._relayout()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout()

    def _relayout(self) -> None:
        width = self.viewport().width()
        columns = max(1, (width - 2 * _SIDE_MARGIN) // TILE_SEL_W)
        left_margin = (width - columns * TILE_SEL_W) // 2
        self._shelves.lay_out(columns, left_margin)
        self._favorites_title.setContentsMargins(left_margin, 0, 0, 0)
        self._content.setContentsMargins(0, self._favorites_centred_top(), 0, _BELOW_THE_FOCUS)

    def _favorites_centred_top(self) -> int:
        favorites_top = (self.viewport().height() - self._tilebar.sizeHint().height()) // 2
        title_height = 0 if self._favorites_title.isHidden() else self._favorites_title.sizeHint().height()
        return max(0, favorites_top - title_height)

    def scroll(self, direction: int) -> None:
        bar = self.verticalScrollBar()
        start = self._stick_target if self._following_stick() else bar.value()
        self._stick_target = max(bar.minimum(), min(start + direction * _STICK_STEP_PX, bar.maximum()))
        if self._scroll_anim is not None:
            self._scroll_anim.stop()
        if self._stick_anim is not None:
            self._stick_anim.stop()
        self._stick_anim = self._animate(self._stick_target, _STICK_GLIDE_MS, QEasingCurve.Type.OutSine)

    def spot_in_sight(self, focused_shelf: int | None) -> PageSpot | None:
        focused = self._tilebar if focused_shelf is None else self._shelves.current_tile(focused_shelf)
        if self._in_sight(focused):
            return None
        middle = self._stick_target + (HEADER_H + self.viewport().height()) // 2
        focused_x = self._centre_of(focused).x()

        def distance(spot: tuple[PageSpot, QWidget]) -> tuple[int, int]:
            centre = self._centre_of(spot[1])
            return abs(centre.y() - middle), abs(centre.x() - focused_x)

        return min(self._spots(), key=distance)[0]

    def _spots(self) -> list[tuple[PageSpot, QWidget]]:
        return [(PageSpot(None), self._tilebar), *(
            (PageSpot(shelf, index), tile)
            for shelf in range(self._shelves.count)
            for index, tile in enumerate(self._shelves.tiles(shelf)))]

    def _in_sight(self, widget: QWidget) -> bool:
        centre = self._centre_of(widget).y()
        return self._stick_target + HEADER_H <= centre <= self._stick_target + self.viewport().height()

    def _centre_of(self, widget: QWidget) -> QPoint:
        return widget.mapTo(self.widget(), widget.rect().center())

    def _following_stick(self) -> bool:
        return self._stick_anim is not None and self._stick_anim.state() == QAbstractAnimation.State.Running

    def _on_favorites_focus(self, focused: bool) -> None:
        self._favorites_title.set_focused(focused)
        if focused and not self._following_stick():
            self._glide_to(0)

    def _bring_into_view(self, tile: QWidget) -> None:
        if not tile.isVisible() or self._following_stick():
            return
        top = tile.mapTo(self.widget(), QPoint(0, 0)).y()
        bottom = top + tile.height()
        shown = self.verticalScrollBar().value()
        if top - _ABOVE_THE_FOCUS < shown:
            self._glide_to(top - _ABOVE_THE_FOCUS)
        elif bottom + _BELOW_THE_FOCUS > shown + self.viewport().height():
            self._glide_to(bottom + _BELOW_THE_FOCUS - self.viewport().height())

    def _glide_to(self, target: int) -> None:
        bar = self.verticalScrollBar()
        target = max(bar.minimum(), min(target, bar.maximum()))
        if self._scroll_anim is not None:
            self._scroll_anim.stop()
        self._scroll_anim = self._animate(target, _SCROLL_ANIM_MS, QEasingCurve.Type.OutCubic)

    def _animate(self, target: int, duration_ms: int, curve: QEasingCurve.Type) -> QPropertyAnimation:
        bar = self.verticalScrollBar()
        anim = QPropertyAnimation(bar, b"value", self)
        anim.setStartValue(bar.value())
        anim.setEndValue(target)
        anim.setDuration(duration_ms)
        anim.setEasingCurve(curve)
        anim.start()
        return anim
