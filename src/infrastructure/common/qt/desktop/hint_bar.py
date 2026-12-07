"""Bottom hint bar: what the gamepad buttons do on the current screen.

A standalone surface — its own layer-shell window, sibling of the Desktop and
the Home Overlay rather than a child of either — so it stays put and merely
swaps content when the Home Overlay appears, instead of fading out and back in.

Which hints to show is the navigation domain's decision
(:mod:`domain.navigation.hints`); this widget only renders the :class:`Hints`
pushed via :meth:`show_hints` (the ``HintBarView`` port).
"""

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QVBoxLayout, QWidget

from domain.navigation.bar_views import HintBarView
from domain.shared.i18n import translate
from infrastructure.common.qt._meta import ProtocolQtMeta
from infrastructure.common.qt.ui import glass, styles
from infrastructure.common.qt.ui.surface_hiding import SurfaceHiding
from infrastructure.common.qt.ui.target_screen import narrower_than_target_screen, target_screen
from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer
from infrastructure.common.qt.ui.top_surface import (
    GNOME_PANEL_CLEARANCE, home_chrome_edge_margin,
    promote_overlay_surface, surface_sized_by_compositor,
)
from infrastructure.common.qt.overlays.home_menu_content import CARD_WIDTH
from kasual_kit.hint_bar import BAR_HEIGHT, BAR_RADIUS, HintBarLook, HintBarWidget
from kasual_kit.hints import Hints
from kasual_kit.glyph_set import GlyphSet

SURFACE_H  = BAR_HEIGHT + GNOME_PANEL_CLEARANCE
_ANCHORS   = Anchor.BOTTOM | Anchor.LEFT | Anchor.RIGHT
_NO_ROOM_FOR_TRIGGERS_NEXT_TO_THE_HOME_MENU_HINTS = False


def _look() -> HintBarLook:
    colors = styles.colors()
    return HintBarLook(background=colors.chrome, text=colors.text_soft, glyph=colors.surface_hi,
                       radius=min(styles.shapes().pill_radius, BAR_RADIUS))


class HintBar(QWidget, HintBarView, metaclass=ProtocolQtMeta):
    """Standalone bottom bar rendering the per-screen gamepad hints."""

    def __init__(self) -> None:
        super().__init__()
        # Own top-level window: frameless, translucent (only the rounded bar is
        # opaque, the surrounding strip is transparent), and click-through.
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setWindowTitle("Kasual Hints")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: transparent;")
        self.setFixedHeight(SURFACE_H)
        self._hiding = SurfaceHiding(self, _ANCHORS)
        self._shows_app_hints = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 0, 16, home_chrome_edge_margin())
        outer.setSpacing(0)

        self._bar = HintBarWidget(
            translate=lambda label: translate("HintBar", label),
            shows_triggers=_NO_ROOM_FOR_TRIGGERS_NEXT_TO_THE_HOME_MENU_HINTS,
            look=_look(),
        )
        self._bar.setFixedWidth(CARD_WIDTH)
        outer.addStretch(1)   # absorbs any surplus surface height above the bar
        outer.addWidget(self._bar, alignment=Qt.AlignmentFlag.AlignHCenter)
        glass.frost(self, lambda: [glass.pane_over(self._bar, self, _look().radius)], watched=[self._bar])

    # ── Surface ──────────────────────────────────────────────────────────────

    def install_surface(self) -> None:
        """Promote to a layer-shell surface anchored across the bottom edge, in
        the overlay layer so it floats above the Desktop (and above fullscreen
        apps when the Home Overlay summons it). Off Wayland this is a no-op and
        :meth:`showEvent` positions the plain top-level window instead."""
        promote_overlay_surface(
            self,
            layer=Layer.OVERLAY,
            anchors=_ANCHORS,
            # -1 (not 0): anchor to the true bottom edge rather than let the
            # compositor shove us up to clear another panel's exclusive zone.
            exclusive_zone=-1,
            keyboard=Keyboard.NONE,
        )

    def paintEvent(self, event) -> None:
        # The semi-transparent background darkens on repaint unless the buffer is
        # wiped first; Source mode replaces rather than blends.
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(event.rect(), Qt.GlobalColor.transparent)

    def showEvent(self, event) -> None:
        super().showEvent(event)

    def hide(self) -> None:
        self._hiding.hide()

    def is_on_screen(self) -> bool:
        return self.isVisible() and not self._hiding.is_hidden

    def show_at_bottom(self) -> None:
        self._hiding.unhide()
        self.position_at_bottom()
        self.show()
        self.raise_()

    # ── Positioning ──────────────────────────────────────────────────────────

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if narrower_than_target_screen(self):
            QTimer.singleShot(0, self.position_at_bottom)

    def position_at_bottom(self) -> None:
        """Size the bar to the bottom strip of the target screen.

        Called by the Desktop *before* show(). Skipped where layer-shell anchors
        already size the surface; on GNOME the position is ignored (Mutter places
        top-levels) but the width must be ours, set before the first map."""
        if surface_sized_by_compositor():
            return
        screen = target_screen()
        if screen is not None:
            g = screen.geometry()
            self.setFixedWidth(g.width())
            self.setGeometry(
                g.x(), g.bottom() - SURFACE_H + 1,
                g.width(), SURFACE_H,
            )

    # ── HintBarView port ─────────────────────────────────────────────────────

    def show_hints(self, hints: Hints) -> None:
        self._shows_app_hints = False
        self._bar.show_hints(hints)
        self._repaint_now()

    def show_app_hints(self, hints: Hints) -> None:
        self._shows_app_hints = True
        self._bar.show_hints(hints, shows_triggers=True, keys_are_ours=False)
        self._repaint_now()

    def shows_app_hints(self) -> bool:
        return self._shows_app_hints

    def use_family(self, family: GlyphSet) -> None:
        self._bar.use_family(family)
        self._repaint_now()

    def _repaint_now(self) -> None:
        # A deferred update() would leave the stale frame on screen until the next event-loop tick.
        self.layout().activate()
        self.repaint()
