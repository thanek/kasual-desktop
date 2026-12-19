"""The sectioned Home menu content — zones, navigation, and rendering.

A plain ``QWidget`` holding the Quick-adjust / Actions / HUD zones the gamepad
drives. It owns no surface and pushes no handler — the host
(:class:`infrastructure.common.qt.desktop.home_surface.HomeSurface`) decides how
it appears and feeds it pad events via :meth:`configure` / :meth:`handle_pad`.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import qtawesome as qta
from PyQt6.QtCore import (
    QEvent, Qt, QSize, QSignalBlocker, QRunnable, QThreadPool, pyqtSignal,
)
from PyQt6.QtGui import QPainterPath, QRegion
from PyQt6.QtWidgets import (
    QWidget, QPushButton, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QSlider,
)

from domain.audio.output import AudioOutputs, active_output_label
from kasual_kit.navigation import Event
from domain.catalog.target import Target
from domain.menu.entry import POWER, RETURN_TO_APP, RETURN_TO_DESKTOP
from domain.menu.home import HomeSection, SectionKind, compose_home_sections
from domain.menu.item import MenuItem
from domain.navigation import hints as nav_hints
from domain.shared.feedback import Cue, Feedback
from domain.system.actions import HIDE_DESKTOP, VOLUME
from domain.system.bounded_value import BoundedValue
from domain.system.brightness import Brightness, BrightnessControl
from domain.system.hud import HUD_OFF, HudControl, HudLevel
from domain.system.power_menu import PowerMenu
from domain.system.volume import Volume, VolumeControl
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.effects.focus_trail import FocusTrail
from infrastructure.common.qt.ui.hover import HoverReporting, ParkedCursorGate

logger = logging.getLogger(__name__)

CARD_WIDTH  = 832
_LIST_WIDTH = round(CARD_WIDTH * 2 / 3)
_QUICK_WIDTH = _LIST_WIDTH
_SELECTED_QUICK_ROW_ALPHA = 40
_SLIDER_ROW_NAME = "sliderrow"


class _SliderFrame(HoverReporting, QFrame):
    """A slider's row, clipping its children to its own corners."""

    def __init__(self) -> None:
        super().__init__()
        self._selected = False
        self.setObjectName(_SLIDER_ROW_NAME)
        self.setFrameShape(QFrame.Shape.NoFrame)

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        fill = (styles.with_alpha(styles.colors().accent, _SELECTED_QUICK_ROW_ALPHA)
                if selected else "transparent")
        self.setStyleSheet(f"#{_SLIDER_ROW_NAME} {{ background-color: {fill};"
                           f" border: 2px solid transparent; border-radius: {self._radius()}px; }}")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.set_selected(self._selected)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), self._radius(), self._radius())
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def _radius(self) -> int:
        return styles.shapes().control(self.height())


class _ValueLabel(QLabel):
    def __init__(self, text: str, widest: list[str]) -> None:
        super().__init__(text)
        self._widest = widest

    def fit_the_widest(self) -> None:
        metrics = self.fontMetrics()
        self.setFixedWidth(max(metrics.horizontalAdvance(sample) for sample in self._widest))

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self.fit_the_widest()


class _MenuCard(HoverReporting, QPushButton):
    def __init__(self, text: str) -> None:
        super().__init__(text)
        self._selected = False

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        styles.style_menu_item(self, styles.shapes().control(self.height()), selected=selected)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.set_selected(self._selected)


class _SliderRow(Protocol):
    def adjust(self, sign: int) -> bool: ...
    def set_from_raw(self, raw: int) -> bool: ...


class _Zone:
    def __init__(self, kind: SectionKind, items: list[MenuItem],
                 widgets: list[QWidget], columns: int = 1,
                 sliders: "list[_SliderRow] | None" = None) -> None:
        self.kind = kind
        self.items = items
        self.widgets = widgets
        self.columns = columns
        self.sliders = sliders or []
        self.index = 0

    @property
    def is_adjustable(self) -> bool:
        return bool(self.sliders)


@dataclass
class _QuickRow:
    """One Quick-adjust slider row, owning its own value mechanics."""
    control: VolumeControl | BrightnessControl
    value: BoundedValue
    slider: QSlider
    vlabel: QLabel

    def adjust(self, sign: int) -> bool:
        return self._commit(self.value.adjusted(sign * type(self.value).STEP))

    def set_from_raw(self, raw: int) -> bool:
        return self._commit(type(self.value)(raw))

    def _commit(self, new: BoundedValue) -> bool:
        if new.value == self.value.value:
            return False
        self.value = new
        self.control.set(new)
        with QSignalBlocker(self.slider):
            self.slider.setValue(new.value)
        self.vlabel.setText(f"{new.value}%")
        return True


@dataclass
class _HudRow:
    hud: HudControl
    level: HudLevel
    slider: QSlider
    vlabel: QLabel

    def adjust(self, sign: int) -> bool:
        return self._commit(self.level.adjusted(sign))

    def set_from_raw(self, raw: int) -> bool:
        return self._commit(self.level.at(raw))

    def _commit(self, new: HudLevel) -> bool:
        if new == self.level:
            return False
        self.level = new
        self.hud.set_level(new)
        with QSignalBlocker(self.slider):
            self.slider.setValue(new.value)
        self.vlabel.setText(new.label)
        return True


class HomeMenuContent(QWidget):
    """The sectioned Home menu as an embeddable, surface-less widget.

    The Power card is a split-button: ``A`` runs the current default, ``Y`` expands
    the Sleep / Restart / Shut Down chooser (the same button that opens a tile's
    popover; picking one runs it and, once confirmed,
    makes it the new default — see :class:`domain.system.power_menu.PowerMenu`). The
    LT/RT triggers adjust global volume regardless of zone or focus.
    """

    # (build generation, row index, action, fetched value) — the generation
    # guards against a value arriving after the menu has since been rebuilt.
    _value_ready = pyqtSignal(int, int, str, object)
    _output_name_ready = pyqtSignal(int, object)

    def __init__(
        self,
        feedback: Feedback,
        volume: VolumeControl,
        brightness: BrightnessControl,
        power: PowerMenu,
        audio_outputs: AudioOutputs,
        hover_gate: ParkedCursorGate,
        gamepad_access_needed: Callable[[], bool] = lambda: False,
    ) -> None:
        super().__init__()
        self._feedback = feedback
        self._hover_gate = hover_gate
        self._volume = volume
        self._audio_outputs = audio_outputs
        self._last_output_name: str | None = None
        self._output_name: QLabel | None = None
        self._brightness = brightness
        self._power = power
        self._gamepad_access_needed = gamepad_access_needed

        self._zones: list[_Zone] = []
        self._active = 0
        self._quick_state: list[_QuickRow] = []   # aligned with the quick zone's items
        # Last value read for each Quick action — reused as the initial slider
        # position on the next open, so re-fetching it can happen off the GUI
        # thread instead of blocking the open animation.
        self._last_values: dict[str, BoundedValue] = {}
        self._build_gen = 0
        self._value_ready.connect(self._on_value_ready)
        self._output_name_ready.connect(self._on_output_name_ready)
        self._on_action: Callable[[MenuItem], None] | None = None
        self._on_cancel: Callable[[], None] | None = None
        self._set_hints: Callable | None = None
        # Optional status header, navigated as zone 0 when present ("up" flows
        # into it); its selection highlight paints on the header itself.
        self._header = None
        self._trail = FocusTrail()
        # Funnel back to the host so it can tear down/collapse its own surface when
        # an item is activated or B is pressed; defaults to a no-op until configure.
        self._request_hide: Callable[[], None] = lambda: None
        # Opens the Power chooser (Sleep/Restart/Shut Down) when Y is pressed on
        # the header's Power button.
        self._on_power_chooser: Callable[[], None] | None = None

        self.setStyleSheet("background: transparent;")
        self._zones_layout = QVBoxLayout(self)
        self._zones_layout.setContentsMargins(0, 0, 0, 0)
        self._zones_layout.setSpacing(14)

    # ── Host API ───────────────────────────────────────────────────────────────

    def configure(
        self,
        foreground: Target | None,
        foreground_is_game: bool,
        hud: HudControl,
        *,
        on_action: Callable[[MenuItem], None],
        on_cancel: Callable[[], None] | None,
        set_hints: Callable | None,
        request_hide: Callable[[], None],
        desktop_minimized: bool = False,
        foreground_pid: int | None = None,
        header=None,
        on_power_chooser: Callable[[], None] | None = None,
    ) -> None:
        """Compose the sections for the current context, build them, and pre-focus
        the card most likely wanted. The host then shows itself and starts feeding
        pad events to :meth:`handle_pad`. ``header`` (a ``HomeHeader``) is added as
        navigable zone 0 when given; ``on_power_chooser`` opens the default-
        power chooser for the header's Power button."""
        self._on_action = on_action
        self._on_cancel = on_cancel
        self._set_hints = set_hints
        self._request_hide = request_hide
        self._header = header
        self._trail = header.trail if header is not None else FocusTrail()
        self._on_power_chooser = on_power_chooser
        self._hud = hud
        sections = compose_home_sections(
            foreground, hud,
            brightness_controllable=self._brightness.is_controllable(),
            power_default=self._power.default_key(),
            foreground_is_game=foreground_is_game,
            foreground_pid=foreground_pid,
            # Network / Notifications live on the header when one is present, so
            # don't repeat them in the Actions grid.
            include_status_actions=header is None,
            gamepad_access_needed=foreground is None and self._gamepad_access_needed(),
        )
        self._build(sections.sections)
        self._focus_default(foreground, desktop_minimized)
        self._start_trail()
        self._render()
        self.sync_hints()

    # ── Host / test seam ──────────────────────────────────────────────────────
    # The properties below expose live state without leaking the backing fields.

    @property
    def zones(self) -> "list[_Zone]":
        """The rendered sections, in zone order (header ⇄ quick ⇄ actions ⇄ hud)."""
        return self._zones

    @property
    def active(self) -> int:
        """The index (into :attr:`zones`) of the section currently holding focus."""
        return self._active

    @active.setter
    def active(self, zone_index: int) -> None:
        self._active = zone_index

    # ── Building ─────────────────────────────────────────────────────────────

    def _build(self, sections: list[HomeSection]) -> None:
        self._build_gen += 1
        while self._zones_layout.count():
            item = self._zones_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._zones = []
        self._quick_state = []

        # The header is zone 0 but contributes no widgets — its buttons live on
        # the external widget, painted via header.set_selected (see _render).
        if self._header is not None:
            items = self._header.nav_items()
            self._zones.append(_Zone(SectionKind.HEADER, items, widgets=[],
                                     columns=len(items)))

        for i, section in enumerate(sections):
            if i:
                self._zones_layout.addWidget(styles.separator())
            if section.kind == SectionKind.QUICK:
                self._zones.append(self._build_quick(section))
            elif section.kind == SectionKind.HUD:
                self._zones.append(self._build_hud(section))
            else:
                self._zones.append(self._build_cards(section))

    def _build_quick(self, section: HomeSection) -> _Zone:
        zone_index = len(self._zones)
        rows: list[QWidget] = []
        for row_i, item in enumerate(section.items):
            control = self._control_for(item.action)
            value = self._last_values.get(item.action) or self._default_value(item.action)
            slider = self._slider(zone_index, row_i, maximum=value.MAX, value=value.value)
            vlabel = self._value_label(f"{value.value}%", widest=[f"{value.MAX}%"])
            caption = self._output_name_caption() if item.action == VOLUME else None
            middle = slider if caption is None else self._with_caption_below(slider, caption)
            rows.append(self._slider_row(zone_index, row_i, item.icon, middle, vlabel))
            if caption is not None:
                self._show_output_name(self._last_output_name)
            self._quick_state.append(_QuickRow(control, value, slider, vlabel))
            self._fetch_value_async(item.action, control, len(self._quick_state) - 1)
        self._add_slider_rows(rows)
        return _Zone(SectionKind.QUICK, section.items, rows, sliders=self._quick_state)

    def _build_hud(self, section: HomeSection) -> _Zone:
        zone_index = len(self._zones)
        item = section.items[0]
        level = self._hud.level()
        slider = self._slider(zone_index, 0, maximum=level.most_detailed, value=level.value)
        vlabel = self._value_label(
            level.label, widest=[level.at(level.most_detailed).label, level.at(HUD_OFF).label])
        caption = self._caption(item.label)
        row = self._slider_row(zone_index, 0, item.icon,
                               self._with_caption_below(slider, caption), vlabel)
        self._add_slider_rows([row])
        return _Zone(SectionKind.HUD, section.items, [row],
                     sliders=[_HudRow(self._hud, level, slider, vlabel)])

    def _slider(self, zone_index: int, row_i: int, *, maximum: int, value: int) -> QSlider:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, maximum)
        slider.setPageStep(1)
        slider.setValue(value)
        slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        slider.setStyleSheet(styles.slider())
        slider.valueChanged.connect(
            lambda raw, zi=zone_index, ci=row_i: self._on_slider(zi, ci, raw))
        return slider

    @staticmethod
    def _value_label(text: str, *, widest: list[str]) -> QLabel:
        vlabel = _ValueLabel(text, widest)
        vlabel.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        vlabel.setStyleSheet(styles.label(18))
        vlabel.ensurePolished()
        vlabel.fit_the_widest()
        return vlabel

    def _slider_row(self, zone_index: int, row_i: int, icon_name: str,
                    middle: QWidget | QVBoxLayout, vlabel: QLabel) -> _SliderFrame:
        row = _SliderFrame()
        row.set_selected(False)
        row.hovered.connect(lambda zi=zone_index, ci=row_i: self._hover_item(zi, ci))
        rl = QHBoxLayout(row)
        rl.setContentsMargins(12, 10, 12, 10)
        rl.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(qta.icon(icon_name, color=styles.colors().text).pixmap(24, 24))
        icon.setStyleSheet("background: transparent;")
        rl.addWidget(icon)
        if isinstance(middle, QVBoxLayout):
            rl.addLayout(middle, 1)
        else:
            rl.addWidget(middle, 1)
        rl.addWidget(vlabel)
        return row

    def _add_slider_rows(self, rows: list[QWidget]) -> None:
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        col = QVBoxLayout(container)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(18)
        for row in rows:
            col.addWidget(row)
        # A maximum width collapses to the slider's size hint under AlignHCenter.
        container.setFixedWidth(_QUICK_WIDTH)
        self._zones_layout.addWidget(container, alignment=Qt.AlignmentFlag.AlignHCenter)

    def _build_cards(self, section: HomeSection) -> _Zone:
        zone_index = len(self._zones)
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        grid = QGridLayout(container)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        cards: list[QWidget] = []
        for idx, item in enumerate(section.items):
            card = _MenuCard("  " + item.label)
            card.setMinimumHeight(58)
            card.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if item.icon:
                card.setIcon(qta.icon(item.icon, color=styles.colors().text))
                card.setIconSize(QSize(22, 22))
            card.set_selected(False)
            card.hovered.connect(lambda zi=zone_index, ci=idx: self._hover_item(zi, ci))
            card.clicked.connect(
                lambda _=False, zi=zone_index, ci=idx: self._click_item(zi, ci))
            grid.addWidget(card, idx, 0)
            cards.append(card)
        container.setFixedWidth(_LIST_WIDTH)
        self._zones_layout.addWidget(container, alignment=Qt.AlignmentFlag.AlignHCenter)
        return _Zone(section.kind, section.items, cards, columns=1)

    @staticmethod
    def _with_caption_below(slider: QSlider, caption: QLabel) -> QVBoxLayout:
        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        column.addWidget(slider)
        column.addWidget(caption)
        return column

    @staticmethod
    def _caption(text: str = "") -> QLabel:
        caption = QLabel(text)
        caption.setStyleSheet(styles.label(14, styles.colors().text_caption))
        return caption

    def _output_name_caption(self) -> QLabel:
        self._output_name = self._caption()
        self._fetch_output_name_async()
        return self._output_name

    def _fetch_output_name_async(self) -> None:
        gen = self._build_gen

        def work() -> None:
            self._output_name_ready.emit(gen, active_output_label(self._audio_outputs))

        QThreadPool.globalInstance().start(QRunnable.create(work))

    def _on_output_name_ready(self, gen: int, name: str | None) -> None:
        if gen != self._build_gen or self._output_name is None:
            return
        self._last_output_name = name
        self._show_output_name(name)

    def _show_output_name(self, name: str | None) -> None:
        self._output_name.setText(name or "")
        self._output_name.setVisible(name is not None)

    def _control_for(self, action: str):
        return self._volume if action == VOLUME else self._brightness

    @staticmethod
    def _default_value(action: str) -> BoundedValue:
        return Volume(Volume.DEFAULT) if action == VOLUME else Brightness(Brightness.DEFAULT)

    def _fetch_value_async(self, action: str, control, row_index: int) -> None:
        """Read the control's current value off the GUI thread — ``pactl`` /
        ``brightnessctl`` are blocking subprocess calls, and running them here
        would hold up the menu's open animation."""
        gen = self._build_gen

        def work() -> None:
            value = control.get()
            self._value_ready.emit(gen, row_index, action, value)

        QThreadPool.globalInstance().start(QRunnable.create(work))

    def _on_value_ready(self, gen: int, row_index: int, action: str, value: BoundedValue) -> None:
        if gen != self._build_gen or row_index >= len(self._quick_state):
            return   # menu was rebuilt/closed while the read was in flight
        self._last_values[action] = value
        row = self._quick_state[row_index]
        row.value = value
        with QSignalBlocker(row.slider):
            row.slider.setValue(value.value)
        row.vlabel.setText(f"{value.value}%")

    def _start_trail(self) -> None:
        zone = self._zones[self._active] if self._zones else None
        if zone is not None and zone.widgets:
            self._trail.start_at(zone.widgets[zone.index])

    def _focus_default(self, foreground: Target | None, desktop_minimized: bool) -> None:
        """Pre-focus the card most likely wanted on open: "Return to {app}" over a
        running app, "Minimize" when Kasual is minimized, else "Return to Home
        screen". Lands in the Actions zone; falls back to the first zone/item."""
        if foreground is not None:
            key = RETURN_TO_APP
        elif desktop_minimized:
            key = HIDE_DESKTOP
        else:
            key = RETURN_TO_DESKTOP
        for zi, zone in enumerate(self._zones):
            if zone.is_adjustable or zone.kind == SectionKind.HEADER:
                continue
            for ci, item in enumerate(zone.items):
                if item.action == key:
                    self._active = zi
                    zone.index = ci
                    return
        self._active = next(
            (zi for zi, z in enumerate(self._zones)
             if not z.is_adjustable and z.kind != SectionKind.HEADER),
            0,
        )

    # ── Navigation ───────────────────────────────────────────────────────────

    def handle_pad(self, event: str) -> None:
        # Triggers (LT/RT) adjust volume regardless of zone or focus — an
        # always-at-hand shortcut.
        if event == Event.VOLUME_DOWN:
            self._nudge_volume(-1)
            return
        if event == Event.VOLUME_UP:
            self._nudge_volume(+1)
            return
        if event == Event.SECTION_PREV:
            self._switch_zone(-1)
            return
        if event == Event.SECTION_NEXT:
            self._switch_zone(+1)
            return
        if event == Event.CANCEL:
            self.cancel()
            return
        zone = self._zones[self._active] if self._zones else None
        if event == Event.ACTIONS:
            focused_on_power = (zone is not None and zone.items
                                and zone.items[zone.index].action == POWER)
            if focused_on_power:
                self._open_dropdown(zone.items[zone.index])
            else:
                self.cancel()
            return
        if zone is None:
            return
        if zone.is_adjustable:
            self._slider_event(zone, event)
        else:
            self._cards_event(zone, event)

    def _switch_zone(self, delta: int) -> None:
        new = max(0, min(self._active + delta, len(self._zones) - 1))
        if new != self._active:
            self._active = new
            zone = self._zones[new]
            if zone.kind == SectionKind.HEADER:
                zone.index = self._header.default_index
            self._render()
            self.sync_hints()
            self._feedback.play(Cue.CURSOR)

    def _cross_to_zone(self, delta: int, *, landing: str) -> None:
        """D-pad up/down spilling past a section's edge moves into the adjacent
        section, landing on its first (when entering from above) or last (from
        below) widget — so the whole overlay reads as one vertical flow. Clamps
        silently at the first/last section. The header is the exception: it
        always lands on its own default button, regardless of entry direction."""
        new = self._active + delta
        if not 0 <= new < len(self._zones):
            return
        self._active = new
        zone = self._zones[new]
        if zone.kind == SectionKind.HEADER:
            zone.index = self._header.default_index
        else:
            zone.index = 0 if landing == "first" else len(zone.items) - 1
        self._render()
        self.sync_hints()
        self._feedback.play(Cue.CURSOR)

    def _slider_event(self, zone: _Zone, event: str) -> None:
        if event == Event.UP:
            if zone.index == 0:
                self._cross_to_zone(-1, landing="last")
            else:
                self._move_within(zone, -1)
        elif event == Event.DOWN:
            if zone.index == len(zone.items) - 1:
                self._cross_to_zone(+1, landing="first")
            else:
                self._move_within(zone, +1)
        elif event == Event.LEFT:
            self._adjust(zone.sliders[zone.index], -1)
        elif event == Event.RIGHT:
            self._adjust(zone.sliders[zone.index], +1)

    def _cards_event(self, zone: _Zone, event: str) -> None:
        n = len(zone.items)
        cols = zone.columns
        i = zone.index
        target = i
        last_row_start = ((n - 1) // cols) * cols
        if event == Event.LEFT and i % cols > 0:
            target = i - 1
        elif event == Event.RIGHT and i % cols < cols - 1 and i + 1 < n:
            target = i + 1
        elif event == Event.UP:
            if i - cols >= 0:
                target = i - cols
            else:
                self._cross_to_zone(-1, landing="last")   # top row → previous section
                return
        elif event == Event.DOWN:
            if i + cols < n:
                target = i + cols
            elif i < last_row_start:
                target = n - 1            # partial last row, not under this column → its last card
            else:
                self._cross_to_zone(+1, landing="first")  # bottom row → next section
                return
        elif event == Event.SELECT:
            self._activate(zone.items[zone.index])
            return
        if target != i:
            zone.index = target
            self._render()
            self.sync_hints()
            self._feedback.play(Cue.CURSOR)

    def _move_within(self, zone: _Zone, delta: int) -> None:
        target = max(0, min(zone.index + delta, len(zone.items) - 1))
        if target != zone.index:
            zone.index = target
            self._render()
            self.sync_hints()
            self._feedback.play(Cue.CURSOR)

    def _adjust(self, slider: _SliderRow, sign: int) -> None:
        if slider.adjust(sign):
            self._feedback.play(Cue.CURSOR)

    def _nudge_volume(self, sign: int) -> None:
        """Adjust global volume from the LT/RT triggers, reflecting it in the
        Quick-adjust slider when one is on screen (it always is, in practice)."""
        state = self._volume_state()
        if state is not None:
            if state.adjust(sign):
                self._feedback.play(Cue.CURSOR)
            return
        value = self._volume.get()
        new = value.adjusted(sign * type(value).STEP)
        if new.value != value.value:
            self._volume.set(new)
            self._feedback.play(Cue.CURSOR)

    def _volume_state(self) -> _QuickRow | None:
        for state in self._quick_state:
            if state.control is self._volume:
                return state
        return None

    def _activate(self, item: MenuItem) -> None:
        if item.action == POWER:
            # A always runs the current default (header Power or in-grid split-
            # button); Y opens the chooser to change it. Hide first — the power
            # action (and its confirm) supersedes the menu.
            self._feedback.play(Cue.SELECT)
            self._request_hide()
            self._power.activate_default()
            return
        self._feedback.play(Cue.SELECT)
        self._request_hide()
        if self._on_action is not None:
            self._on_action(item)

    def cancel(self) -> None:
        self._feedback.play(Cue.POPUP_CLOSE)
        self._request_hide()
        if self._on_cancel is not None:
            self._on_cancel()

    # ── Mouse (hover / click) — parity with the tile bar ─────────────────────

    def _hover_item(self, zone_i: int, item_i: int) -> None:
        if not self._hover_gate.lets_through():
            return
        zone = self._zones[zone_i]
        if self._active == zone_i and zone.index == item_i:
            return
        self._active = zone_i
        zone.index = item_i
        self._render()
        self.sync_hints()
        self._feedback.play(Cue.CURSOR)

    def _click_item(self, zone_i: int, item_i: int) -> None:
        """Left-click on a card: select it, then activate (as gamepad A does)."""
        zone = self._zones[zone_i]
        self._active = zone_i
        zone.index = item_i
        self._activate(zone.items[item_i])

    def _on_slider(self, zone_i: int, item_i: int, raw: int) -> None:
        """A user drag on a quick-adjust slider: select the row and set the level.
        Programmatic setValue is signal-blocked at the source, so this only ever
        runs for genuine drags; the row snaps the handle to any domain re-clamp."""
        self._active = zone_i
        self._zones[zone_i].index = item_i
        self._zones[zone_i].sliders[item_i].set_from_raw(raw)
        self._render()
        self.sync_hints()

    # ── Header zone mouse — routed from the Desktop while the menu is open ──────

    def _header_zone(self) -> int | None:
        return next((zi for zi, z in enumerate(self._zones)
                     if z.kind == SectionKind.HEADER), None)

    def hover_header(self, index: int) -> None:
        zi = self._header_zone()
        if zi is not None:
            self._hover_item(zi, index)

    def activate_header(self, index: int) -> None:
        zi = self._header_zone()
        if zi is not None:
            self._click_item(zi, index)

    def context_header(self, index: int) -> None:
        """Right-click on a header button while the menu is open: open its chooser
        (only Power has one); a no-op on the others."""
        zi = self._header_zone()
        if zi is None:
            return
        zone = self._zones[zi]
        self._active = zi
        zone.index = index
        self._render()
        self._open_dropdown(zone.items[index])

    # ── Power chooser (Y on the header's Power button) ────────────────────────

    def _open_dropdown(self, item: MenuItem) -> None:
        """Y on Power opens the Sleep/Restart/Shut Down chooser; a no-op on any
        other item."""
        if item.action != POWER:
            return
        self._on_power_chooser()

    # ── Rendering ────────────────────────────────────────────────────────────

    def _render(self) -> None:
        for zi, zone in enumerate(self._zones):
            active = zi == self._active
            if zone.kind == SectionKind.HEADER:
                # The header paints its own selection; None clears it when the zone
                # isn't active.
                self._header.set_selected(zone.index if active else None)
                continue
            for wi, widget in enumerate(zone.widgets):
                widget.set_selected(active and wi == zone.index)
            if active and zone.widgets:
                self._trail.move_to(zone.widgets[zone.index])

    def sync_hints(self) -> None:
        if self._set_hints is None or not self._zones:
            return
        zone = self._zones[self._active]
        if zone.is_adjustable:
            hints = nav_hints.OVERLAY_QUICK
        elif zone.kind == SectionKind.HEADER:
            # The header row navigates left/right; Y/Options only applies to
            # whichever button the header itself says has a menu.
            hints = (nav_hints.OVERLAY_HEADER_POWER if self._header.has_menu_at(zone.index)
                     else nav_hints.OVERLAY_HEADER)
        else:
            hints = nav_hints.OVERLAY_ACTIONS
        self._set_hints(hints)
