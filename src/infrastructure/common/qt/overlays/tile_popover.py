"""Small popover menu shown above a focused tile."""

import logging
from collections.abc import Callable

import qtawesome as qta
from PyQt6.QtCore import Qt, QEvent, QPoint, QRect, QSize, pyqtSignal
from PyQt6.QtWidgets import QFrame, QWidget, QVBoxLayout, QPushButton, QApplication

from domain.input.pad_control import PadControl
from kasual_kit.corners import concentric
from kasual_kit.navigation import Event
from domain.menu.cursor import MenuCursor
from domain.menu.entry import SEPARATOR
from domain.menu.item import MenuItem
from domain.shared.feedback import Cue, Feedback
from infrastructure.common.qt.ui import effects, glass, glass_pane, styles
from infrastructure.common.qt.ui.effects.effect import BOTTOM_EDGE, TOP_EDGE
from infrastructure.common.qt.ui.effects.focus_trail import FocusTrail
from infrastructure.common.qt.ui.effects.sway import pane_in_motion
from infrastructure.common.qt.ui.pointer_shield import PointerShield
from infrastructure.common.qt.ui.popover_surface import PopoverSurface

logger = logging.getLogger(__name__)

_CARD_OUTLINE_ALPHA = 18
_ROW_INSET_PX = 8
_ROW_HEIGHT_PX = 70
_SEPARATOR_ALPHA = 28
_GLASS_TINT_TOP_ALPHA = 100
_GLASS_TINT_BOTTOM_ALPHA = 75


def _card_radius() -> int:
    return styles.shapes().menu(_ROW_HEIGHT_PX, _ROW_INSET_PX)


class TilePopoverMenu(QWidget):
    """Small popover menu rendered as a child widget of Desktop, positioned above a tile."""

    closed = pyqtSignal()
    gone = pyqtSignal()

    def __init__(
        self,
        items: list[MenuItem],
        on_select: Callable[[MenuItem], None],
        gamepad: PadControl,
        feedback: Feedback,
        parent: QWidget,
        *,
        initial_index: int = 0,
    ) -> None:
        self._surface = PopoverSurface() if glass.frosting() else None
        super().__init__(self._surface or parent)
        self._items = items
        self._on_select = on_select
        self._gamepad = gamepad
        self._feedback = feedback
        self._closed = False
        self._trail = FocusTrail()
        self._origin = BOTTOM_EDGE
        # Vertical menu navigation lives in the domain; this widget owns only
        # presentation.
        self._cursor = MenuCursor(
            count=lambda: len(self._items),
            render=self._render_selection,
            on_activate=self._on_btn_clicked,
            on_dismiss=self._dismiss,
            feedback=feedback,
            wrap=True,
            is_selectable=lambda i: self._items[i].action != SEPARATOR,
        )

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._card = QWidget()
        self._card.setObjectName("popovercard")
        self._card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._dress_card()
        card_layout = QVBoxLayout(self._card)
        card_layout.setContentsMargins(_ROW_INSET_PX, _ROW_INSET_PX, _ROW_INSET_PX, _ROW_INSET_PX)
        card_layout.setSpacing(4)
        layout.addWidget(self._card)
        window = self._surface or self
        glass.frost(window, lambda: [self._card_pane(window)],
                    watched=[self._card])

        # One widget per item, parallel to `items` so a row index maps straight to
        # an item index. Separators are non-interactive dividers; the cursor skips
        # them, so they never carry the selection highlight.
        self._rows: list[QWidget] = []

        def _bind_hover(btn: QPushButton, idx: int) -> None:
            def _enter(event) -> None:
                QPushButton.enterEvent(btn, event)
                self._on_hover(idx)
            btn.enterEvent = _enter

        for i, item in enumerate(items):
            if item.action == SEPARATOR:
                row = self._make_separator()
            else:
                row = QPushButton(item.label)
                row.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                row.setMinimumSize(220, _ROW_HEIGHT_PX)
                # Items that carry a glyph (e.g. the power dropdown's
                # sleep/restart/shut-down) show it beside the label; icon-less
                # items (the tile menu) are unchanged.
                if item.icon:
                    row.setIcon(qta.icon(item.icon, color=styles.colors().text))
                    row.setIconSize(QSize(20, 20))
                row.clicked.connect(lambda checked=False, idx=i: self._on_btn_clicked(idx))
                _bind_hover(row, i)
            card_layout.addWidget(row)
            self._rows.append(row)

        # Open focused on *initial_index* (e.g. the current default power action),
        # so the dropdown lands on it — highlighted — with no separate marker.
        self._cursor.reset(initial_index)
        self._gamepad.push_handler(self._handle_pad)
        self._feedback.play(Cue.POPUP_OPEN)
        QApplication.instance().installEventFilter(self)

    @property
    def items(self) -> list[MenuItem]:
        return self._items

    @property
    def focused_index(self) -> int:
        return self._cursor.index

    def show_above(self, tile: QWidget) -> None:
        """Position and display the popover above *tile*."""
        self._show_anchored(tile, below=False)

    def show_below(self, anchor: QWidget, *, gap: int = 12) -> None:
        """Position and display the popover below *anchor* (e.g. a top-bar button,
        which has no room above it). *gap* is the clearance below the anchor."""
        self._show_anchored(anchor, below=True, gap=gap)

    def _show_anchored(self, anchor: QWidget, *, below: bool, gap: int = 12) -> None:
        if self._surface:
            self._surface.cover()
        self.adjustSize()
        anchor_global = anchor.mapToGlobal(QPoint(0, 0))
        parent_global = self.parent().mapToGlobal(QPoint(0, 0))
        ax = anchor_global.x() - parent_global.x()
        ay = anchor_global.y() - parent_global.y()
        x = ax + (anchor.width() - self.width()) // 2
        y = ay + anchor.height() + gap if below else ay - self.height() - gap
        self.move(x, max(0, y))
        self._origin = TOP_EDGE if below else BOTTOM_EDGE
        effects.worn().panel_enters(self, self._origin)
        self.show()
        self.raise_()

    # ── Gamepad handler ────────────────────────────────────────────────────

    def _handle_pad(self, event: str) -> None:
        if event == Event.ACTIONS:
            self._dismiss()
            return
        self._cursor.handle_pad(event)

    # ── Internal ───────────────────────────────────────────────────────────

    def _dismiss(self, play_sound: bool = True) -> None:
        if not self._closed:
            self._closed = True
            self._gamepad.pop_handler(self._handle_pad)
            QApplication.instance().removeEventFilter(self)
            if play_sound:
                self._feedback.play(Cue.POPUP_CLOSE)
            self.closed.emit()
            PointerShield(self)
            effects.worn().panel_leaves(self, self._origin, self._tear_down)

    def eventFilter(self, obj, event) -> bool:
        if (event.type() == QEvent.Type.MouseButtonPress
                and not self._closed
                and isinstance(obj, QWidget)):
            click_global = obj.mapToGlobal(event.pos())
            our_rect = QRect(self.mapToGlobal(QPoint(0, 0)), self.size())
            if not our_rect.contains(click_global):
                self._dismiss()
        return False

    def _on_btn_clicked(self, idx: int) -> None:
        item = self._items[idx]
        self._dismiss(play_sound=False)
        self._on_select(item)

    def _on_hover(self, idx: int) -> None:
        self._cursor.hover(idx)

    def pause(self) -> None:
        if not self._closed:
            self._gamepad.pop_handler(self._handle_pad)
            if self._surface:
                self._surface.withdraw()

    def resume(self) -> None:
        if not self._closed:
            self._gamepad.push_handler(self._handle_pad)
            if self._surface:
                self._surface.cover()

    def cancel(self) -> None:
        if not self._closed:
            self._gamepad.pop_handler(self._handle_pad)
            self._closed = True
            self._tear_down()

    def _tear_down(self) -> None:
        self.hide()
        self.gone.emit()
        if self._surface:
            self._surface.withdraw()
            self._surface.deleteLater()
        else:
            self.deleteLater()

    def _card_pane(self, window: QWidget) -> glass.Pane | None:
        pane = glass.pane_over(self._card, window, _card_radius())
        sways_with_its_window = window is self
        return pane if sways_with_its_window else pane_in_motion(pane, self)

    def _dress_card(self) -> None:
        radius = _card_radius()
        card_color = styles.colors().chrome if styles.glassy() else styles.colors().card_solid
        self._card.setStyleSheet(
            f"#popovercard {{ background-color: {card_color};"
            f" border-radius: {radius}px;"
            f" border: 1px solid {styles.with_alpha(styles.colors().text, _CARD_OUTLINE_ALPHA)}; }}"
        )
        if not glass.refracting():
            glass_pane.line_with_home(
                self._card, radius,
                (styles.colors().chrome, _GLASS_TINT_TOP_ALPHA, _GLASS_TINT_BOTTOM_ALPHA))

    def _make_separator(self) -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(
            f"background-color: {styles.with_alpha(styles.colors().text, _SEPARATOR_ALPHA)}; border: none;")
        return line

    def _render_selection(self, index: int) -> None:
        radius = concentric(_card_radius(), _ROW_INSET_PX)
        for i, row in enumerate(self._rows):
            if not isinstance(row, QPushButton):
                continue   # separators never highlight
            styles.style_menu_item(row, radius, selected=i == index)
        self._trail.move_to(self._rows[index])
