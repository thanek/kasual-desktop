"""The rounded bar of pad hints, drawn with the glyphs of the pad in the player's hands."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import qtawesome as qta
from PyQt6.QtCore import QEvent, QObject, QSize, Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QWidget

from kasual_kit.glyph_set import KEYBOARD, GlyphSet
from kasual_kit.glyphs import FACE_BUTTONS, SHOULDER_BUTTONS, glyph_text, key_as_written, keyboard_key
from kasual_kit.hint_bar_geometry import BAR_HEIGHT, CARD_WIDTH, GLYPH_SIZE, kasual_desktop_bottom_margin
from kasual_kit.hints import Button, ButtonHint, Direction, Hints
from kasual_kit.menu_shortcut import PRESS_OF_HOME, MenuShortcut, ShortcutPart
from kasual_kit.pad_controls import PadFamily
from kasual_kit.palette import CHROME_BG, HINT_TEXT, SURFACE_HI

SIDE_MARGIN = 16

ICON_PX    = 15
BAR_RADIUS = BAR_HEIGHT // 2
KEYCAP_RADIUS = 6
KEYCAP_PADDING_PX = 8

_CLUSTER_GAP = 20
_ACTION_GAP  = 22

_ARROWS = {
    Direction.LEFT:  "fa5s.arrow-left",
    Direction.RIGHT: "fa5s.arrow-right",
    Direction.UP:    "fa5s.arrow-up",
    Direction.DOWN:  "fa5s.arrow-down",
}

_ICON_BUTTONS = {
    Button.START: "fa5s.bars",
    Button.SELECT: "fa5s.clone",
    Button.HOME:  "fa5s.home",
}

_STICK_BUTTONS = {Button.L3: "L3", Button.R3: "R3"}

_HOLD_ICON = "fa5s.hourglass-half"
_HOLD_ICON_PX = 12


@dataclass(frozen=True)
class HintBarLook:
    background: str = CHROME_BG
    text: str = HINT_TEXT
    glyph: str = SURFACE_HI
    radius: int = BAR_RADIUS


def _as_written(text: str) -> str:
    return text


class HintBarWidget(QWidget):
    def __init__(self, translate: Callable[[str], str] = _as_written,
                 shows_triggers: bool = True, parent: QWidget | None = None,
                 look: HintBarLook = HintBarLook()) -> None:
        super().__init__(parent)
        self._translate = translate
        self._shows_triggers = shows_triggers
        self._look = look
        self._family: GlyphSet = PadFamily.XBOX
        self._pad_family = PadFamily.XBOX
        self._hints: Hints | None = None
        self._triggers_now = shows_triggers
        self._keys_are_ours = True
        self._menu_shortcut = PRESS_OF_HOME
        self.setObjectName("hintbar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedHeight(BAR_HEIGHT)
        self.setStyleSheet(f"#hintbar {{ background-color: {look.background}; border-radius: {look.radius}px; }}")
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(20, 0, 20, 0)
        self._row.setSpacing(0)

    @property
    def family(self) -> GlyphSet:
        return self._family

    def show_hints(self, hints: Hints, *, shows_triggers: bool | None = None,
                   keys_are_ours: bool = True) -> None:
        triggers_now = self._shows_triggers if shows_triggers is None else shows_triggers
        if (hints is self._hints and triggers_now == self._triggers_now
                and keys_are_ours == self._keys_are_ours):
            return
        self._hints = hints
        self._triggers_now = triggers_now
        self._keys_are_ours = keys_are_ours
        self._rebuild()

    def use_family(self, family: GlyphSet) -> None:
        if family is self._family:
            return
        self._family = family
        if isinstance(family, PadFamily):
            self._pad_family = family
        self._rebuild()

    def keys_used(self) -> None:
        self.use_family(KEYBOARD)

    def pad_used(self) -> None:
        self.use_family(self._pad_family)

    def use_menu_shortcut(self, shortcut: MenuShortcut) -> None:
        if shortcut != self._menu_shortcut:
            self._menu_shortcut = shortcut
            self._rebuild()

    def width_that_fits(self) -> int:
        return max(CARD_WIDTH, self._row.sizeHint().width())

    def glyph_text(self, button: Button) -> str:
        return glyph_text(button, self._glyphs_now())

    def _glyphs_now(self) -> GlyphSet:
        return self._family if self._keys_are_ours else self._pad_family

    def _rebuild(self) -> None:
        self._clear()
        hints = self._hints
        if hints is None:
            return
        if hints.directions:
            self._add_cluster(self._directions(hints.directions, hints.nav_label))
        if hints.adjust:
            self._add_cluster(self._directions(hints.adjust, hints.adjust_label))
        if hints.bumpers:
            self._add_cluster(self._pair(hints.bumpers))
        if hints.triggers and self._triggers_now:
            self._add_cluster(self._pair(hints.triggers))
        if hints.overlay is not None:
            self._row.addWidget(self._overlay_hint(hints.overlay))
        self._row.addSpacing(_ACTION_GAP)
        self._row.addStretch(1)
        for index, action in enumerate(self._actions_now(hints)):
            if index:
                self._row.addSpacing(_ACTION_GAP)
            self._row.addWidget(self._hint(action))
        self._show_the_new_glyphs_before_painting()
        self._row.activate()
        self.repaint()

    def _actions_now(self, hints: Hints) -> list[ButtonHint]:
        return [hint for hint in hints.actions
                if not (hint.pad_only and self._glyphs_now() is KEYBOARD)]

    def _show_the_new_glyphs_before_painting(self) -> None:
        for index in range(self._row.count()):
            widget = self._row.itemAt(index).widget()
            if widget is not None:
                widget.show()

    def _add_cluster(self, cluster: QWidget) -> None:
        self._row.addWidget(cluster)
        self._row.addSpacing(_CLUSTER_GAP)

    def _clear(self) -> None:
        while self._row.count():
            widget = self._row.takeAt(0).widget()
            if widget is not None:
                # setParent(None) instead would flash each old glyph as a top-level window on KWin.
                widget.hide()
                widget.deleteLater()

    def _hint(self, hint: ButtonHint) -> QWidget:
        return _holder([self._button_glyph(hint), self._label(hint.label)], spacing=8)

    def _overlay_hint(self, hint: ButtonHint) -> QWidget:
        if hint.button is not Button.HOME:
            return self._hint(hint)
        glyphs: list[QWidget] = []
        for part in self._menu_shortcut.parts:
            if glyphs:
                glyphs.append(self._label("+"))
            glyphs.append(self._shortcut_glyph(part))
        if self._menu_shortcut.is_hold:
            glyphs.append(_hold_mark(self._look.text))
        return _holder([*glyphs, self._label(hint.label)], spacing=4, gap_before_last=4)

    def _shortcut_glyph(self, part: ShortcutPart) -> QLabel:
        if isinstance(part, Direction):
            return _arrow(part)
        return self._pad_glyph(part)

    def _directions(self, directions: tuple[Direction, ...], label: str) -> QWidget:
        return _holder([*(_arrow(direction) for direction in directions), self._label(label)],
                       spacing=4, gap_before_last=4)

    def _pair(self, pair: tuple[ButtonHint, ...]) -> QWidget:
        return _holder([*(self._button_glyph(hint) for hint in pair), self._label(pair[0].label)],
                       spacing=4, gap_before_last=4)

    def _button_glyph(self, hint: ButtonHint) -> QLabel:
        key = self._key_for(hint) if self._family is KEYBOARD else None
        if key is not None:
            return _keycap(key, self._look.glyph)
        return self._pad_glyph(hint.button)

    def _key_for(self, hint: ButtonHint) -> str | None:
        if hint.key is not None:
            return key_as_written(hint.key)
        return keyboard_key(hint.button) if self._keys_are_ours else None

    def _pad_glyph(self, button: Button) -> QLabel:
        face = FACE_BUTTONS[self._pad_family].get(button)
        if face is not None:
            letter, background, foreground = face
            return _disc_letter(letter, background or self._look.glyph, foreground)
        shoulder = SHOULDER_BUTTONS[self._pad_family].get(button) or _STICK_BUTTONS.get(button)
        if shoulder is not None:
            return _pill(shoulder, self._look.glyph)
        return _disc_icon(_ICON_BUTTONS[button], self._look.glyph)

    def _label(self, text: str) -> QLabel:
        label = QLabel(self._translate(text))
        label.setStyleSheet(f"color: {self._look.text}; font-size: 14px; background: transparent;")
        return label


class BottomDock(QObject):
    def __init__(self, bar: HintBarWidget, host: QWidget) -> None:
        super().__init__(bar)
        self._bar = bar
        self._host = host
        bar.setParent(host)
        host.installEventFilter(self)
        bar.installEventFilter(self)
        self._place()
        bar.raise_()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._host and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._place()
            self._bar.raise_()
        elif watched is self._bar and event.type() == QEvent.Type.LayoutRequest:
            self._place()
        return False

    def _place(self) -> None:
        width = min(self._bar.width_that_fits(), self._host.width() - 2 * SIDE_MARGIN)
        self._bar.setGeometry(
            (self._host.width() - width) // 2,
            self._host.height() - BAR_HEIGHT - kasual_desktop_bottom_margin(),
            width, BAR_HEIGHT,
        )


def _holder(widgets: list[QWidget], spacing: int, gap_before_last: int = 0) -> QWidget:
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(spacing)
    for widget in widgets[:-1]:
        row.addWidget(widget)
    row.addSpacing(gap_before_last)
    row.addWidget(widgets[-1])
    holder = QWidget()
    holder.setStyleSheet("background: transparent;")
    holder.setLayout(row)
    return holder


def _arrow(direction: Direction) -> QLabel:
    label = QLabel()
    label.setFixedSize(GLYPH_SIZE, GLYPH_SIZE)
    label.setStyleSheet("background: transparent;")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setPixmap(qta.icon(_ARROWS[direction], color="white").pixmap(QSize(ICON_PX + 3, ICON_PX + 3)))
    return label


def _hold_mark(color: str) -> QLabel:
    label = QLabel()
    label.setStyleSheet("background: transparent;")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setPixmap(qta.icon(_HOLD_ICON, color=color).pixmap(QSize(_HOLD_ICON_PX, _HOLD_ICON_PX)))
    return label


def _pill(text: str, background: str) -> QLabel:
    label = QLabel(text)
    label.setFixedSize(GLYPH_SIZE + 12, GLYPH_SIZE)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(
        f"background-color: {background}; color: white; border-radius: {GLYPH_SIZE // 2}px;"
        " font-weight: bold; font-size: 12px;"
    )
    return label


def _keycap(text: str, background: str) -> QLabel:
    label = QLabel(text)
    label.setFixedHeight(GLYPH_SIZE)
    label.setMinimumWidth(GLYPH_SIZE)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(
        f"background-color: {background}; color: white; border-radius: {KEYCAP_RADIUS}px;"
        f" padding: 0 {KEYCAP_PADDING_PX}px; font-weight: bold; font-size: 12px;"
    )
    return label


def _disc_letter(letter: str, background: str, foreground: str) -> QLabel:
    label = QLabel(letter)
    label.setFixedSize(GLYPH_SIZE, GLYPH_SIZE)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(
        f"background-color: {background}; color: {foreground}; border-radius: {GLYPH_SIZE // 2}px;"
        " font-weight: bold; font-size: 14px;"
    )
    return label


def _disc_icon(glyph: str, background: str) -> QLabel:
    label = QLabel()
    label.setFixedSize(GLYPH_SIZE, GLYPH_SIZE)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(f"background-color: {background}; border-radius: {GLYPH_SIZE // 2}px;")
    label.setPixmap(qta.icon(glyph, color="white").pixmap(QSize(ICON_PX, ICON_PX)))
    return label
