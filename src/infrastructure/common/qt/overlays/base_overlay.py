"""Base class for full-screen layer-shell overlays managed by PadControl."""

import logging
from collections.abc import Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from domain.input.pad_control import PadControl
from domain.shared.feedback import Cue, Feedback
from infrastructure.common.qt.ui import effects, glass, glass_pane, styles, top_surface
from infrastructure.common.qt.ui.effects.effect import CENTRE
from infrastructure.common.qt.ui.effects.focus_trail import FocusTrail
from infrastructure.common.qt.ui.effects.sway import pane_in_motion
from infrastructure.common.qt.ui.layer_shell import Layer, Anchor, Keyboard
from infrastructure.common.qt.ui.surface_hiding import SurfaceHiding
from infrastructure.common.qt.ui.pointer_shield import PointerShield
from infrastructure.common.qt.ui.screen_cover import ScreenCover
from infrastructure.common.qt.ui.toggle_switch import ToggleSwitch
from infrastructure.common.qt.ui.top_surface import promote_overlay_surface

logger = logging.getLogger(__name__)

_HOME_TINT_TOP_ALPHA = 110
_HOME_TINT_BOTTOM_ALPHA = 85
_MESSAGE_CARD_WIDTH = 680


class BaseOverlay(QWidget):
    """
    Base class for modal overlays (ConfirmDialog, NotificationsOverlay, InfoDialog).

    Each is a standalone wlr-layer-shell surface in the `overlay` layer, so it
    sits above the KD Desktop, normal windows, and fullscreen games. The
    translucent backdrop dims whatever shows through; subclasses add a centered
    card on top.

    Manages the gamepad lifetime (push/pop_handler) and pause()/resume() used
    by Desktop.

    Subclass should:
      1. Call super().__init__(gamepad, self._handle_pad, feedback)
      2. Build the UI
      3. Call self._show() at the end of __init__ (optionally after a sound)
    """

    gone = pyqtSignal()

    def __init__(
        self,
        gamepad: PadControl,
        handler: Callable[[str], None],
        feedback: Feedback,
        parent: QWidget | None = None,   # accepted for API compat; always top-level
        *,
        keyboard: Keyboard = Keyboard.NONE,
        dim: bool = True,
    ) -> None:
        super().__init__()
        self._gamepad = gamepad
        self._handler = handler
        self._feedback = feedback
        self._keyboard = keyboard
        self._closed  = False
        self._trail = FocusTrail()
        self._entered = False
        self._card: QWidget | None = None
        self._above: BaseOverlay | None = None

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setWindowTitle("Kasual Overlay")
        self.setStyleSheet(
            f"background-color: {styles.colors().overlay_dim};" if dim else "background: transparent;"
        )
        # keyboard defaults to NONE: taking keyboard interactivity deactivates a
        # fullscreen app underneath, revealing the DE panels it hides. An overlay
        # shown when nothing is fullscreen (e.g. onboarding) can opt into it.
        promote_overlay_surface(
            self,
            layer=Layer.OVERLAY,
            anchors=Anchor.ALL,
            exclusive_zone=-1,
            keyboard=keyboard,
        )
        self._hiding = SurfaceHiding(self, Anchor.ALL)
        self._screen_cover = ScreenCover(self, self._hiding)

    def _show(self) -> None:
        """Register the gamepad handler and display the overlay."""
        self._gamepad.push_handler(self._handler)
        if self._card is not None and not self._entered:
            self._entered = True
            effects.worn().panel_enters(self._card, CENTRE)
        self._screen_cover.cover()
        self.raise_()
        # Grab Wayland activation only when this overlay opted into keyboard input
        # (see make_layer_surface above) — otherwise it would uncover the DE
        # panels hidden behind a fullscreen app.
        if self._keyboard != Keyboard.NONE:
            self.activateWindow()
            self.setFocus()
        if top_surface.in_use().pad_follows_focus:
            top_surface.in_use().take_keyboard(self)

    def focus_is_on_a_switch(self) -> bool:
        focused = self._trail.focused
        return focused is not None and focused.findChild(ToggleSwitch) is not None

    def open_above(self, child: "BaseOverlay") -> None:
        self._above = child
        shield = PointerShield(self)
        child.gone.connect(shield.deleteLater)

    def _open_above(self) -> "BaseOverlay | None":
        return self._above if self._above is not None and not self._above._closed else None

    def pause(self) -> None:
        """Temporarily hide the overlay (e.g. when the Desktop is minimized)."""
        if (above := self._open_above()) is not None:
            above.pause()
        if not self._closed:
            self._gamepad.pop_handler(self._handler)
            self._hiding.hide()

    def resume(self) -> None:
        """Restore the overlay after a pause."""
        if not self._closed:
            self._show()
        if (above := self._open_above()) is not None:
            above.resume()

    # ── Card / closing (shared by all centred dialogs) ───────────────────────

    def build_card(self, width: int) -> QWidget:
        self._card = styles.make_card(width)
        centred = QVBoxLayout(self)
        centred.setAlignment(Qt.AlignmentFlag.AlignCenter)
        centred.addWidget(self._card)
        if not glass.refracting():
            glass_pane.line_with_home(self._card, styles.shapes().card_radius,
                                      (styles.colors().chrome, _HOME_TINT_TOP_ALPHA, _HOME_TINT_BOTTOM_ALPHA))
        glass.frost(self, lambda: [self._card_pane()],
                    watched=[self._card])
        return self._card

    def build_message_card(self, message: str) -> QVBoxLayout:
        layout = QVBoxLayout(self.build_card(_MESSAGE_CARD_WIDTH))
        layout.setContentsMargins(48, 48, 48, 48)
        layout.setSpacing(36)
        label = QLabel(message)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setWordWrap(True)
        label.setStyleSheet(styles.label(26))
        layout.addWidget(label)
        return layout

    def _card_pane(self) -> glass.Pane | None:
        return pane_in_motion(glass.pane_over(self._card, self, styles.shapes().card_radius), self._card)

    def _leave_the_screen(self) -> None:
        if self._card is None:
            self._hiding.retire()
            return
        PointerShield(self)
        effects.worn().panel_leaves(self._card, CENTRE, self._hiding.retire)

    def _dismiss(self, *, sound: Cue | None = None) -> bool:
        """Tear the overlay down once: deregister the pad handler, leave, give up.

        Returns False if it was already closed, so callers can guard one-shot
        side effects (callbacks, signals). Optionally plays a close sound.
        """
        if self._closed:
            return False
        self._closed = True
        logger.info("%s closing", type(self).__name__)
        self._gamepad.pop_handler(self._handler)
        if sound is not None:
            self._feedback.play(sound)
        self._leave_the_screen()
        self.gone.emit()
        return True

    def cancel(self) -> None:
        """Close without callbacks, dropping any pending action (group dismiss,
        or when the underlying app vanished).

        Idempotent and tolerant of an already-closed overlay: still ensures the
        widget leaves the screen and is given up."""
        if (above := self._open_above()) is not None:
            above.cancel()
        if not self._closed:
            self._closed = True
            self._gamepad.pop_handler(self._handler)
            self.gone.emit()
        self._hiding.retire()

    def _on_outside_click(self) -> None:
        """Action when the backdrop (outside the card) is clicked. Default: keep
        the overlay open. Dismissable dialogs override this."""

    def mousePressEvent(self, event) -> None:
        if self._card is not None and not self._card.geometry().contains(event.pos()):
            self._on_outside_click()
        else:
            super().mousePressEvent(event)
