"""Tests for HomeSurface — the persistent collapse/expand Home-view surface (§8 / Faza 5).

Offscreen widget tests: drive expand/collapse and the embedded content's pad
handler, asserting the morph state, the gamepad handler push/pop, the hint
begin/end bracketing, and that activating an item dispatches and collapses. The
sectioned content's own navigation is covered by test_home_sections (the pure
model); here we test the surface's lifecycle and side effects.
"""

from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtCore import QEvent, QObject, QPoint, QPointF, Qt
from PyQt6.QtGui import QImage, QResizeEvent
from PyQt6.QtWidgets import QApplication, QLabel

from domain.audio.output import AudioOutput
from domain.catalog.target import AppTarget
from kasual_kit.navigation import Event
from domain.menu.entry import HUD_LEVEL, POWER, RETURN_TO_APP, RETURN_TO_DESKTOP
from domain.system.actions import GAMEPAD_ACCESS, HIDE_DESKTOP, NETWORK
from domain.system.brightness import Brightness
from domain.system.hud import HUD_OFF, HudLevel
from domain.system.volume import Volume
from infrastructure.common.qt.desktop.home_surface import CONTENT_H, MORPH_MS, HomeSurface
from infrastructure.common.qt.ui import styles, top_surface
from tests.pointer import enter




@pytest.fixture(autouse=True)
def _dispose(qapp):
    yield
    for widget in QApplication.topLevelWidgets():
        if isinstance(widget, HomeSurface):
            widget.hide()
            widget.deleteLater()
    qapp.processEvents()


class FakeVolume:
    def __init__(self, value=50):
        self._v = Volume(value)
        self.sets = []

    def get(self):
        return self._v

    def set(self, v):
        self._v = v
        self.sets.append(v.value)


class FakeBrightness:
    def __init__(self, value=70, controllable=True):
        self._v = Brightness(value)
        self._controllable = controllable

    def get(self):
        return self._v

    def set(self, v):
        self._v = v

    def is_controllable(self):
        return self._controllable


class FakeAudioOutputs:
    def __init__(self, outputs=(), active=None):
        self._outputs = list(outputs)
        self._active = active

    def available(self):
        return self._outputs

    def active(self):
        return self._active

    def activate(self, output_id):
        self._active = output_id


class FakePowerMenu:
    def __init__(self):
        self.activated = 0

    def default_key(self):
        from domain.system.actions import SLEEP
        return SLEEP

    def activate_default(self):
        self.activated += 1

    def select(self, key):
        ...


class Spy:
    """Records calls so the test can assert the dispatch/hint bracketing."""

    def __init__(self):
        self.actions = []
        self.hints = []          # True begin, False end
        self.pushed_hints = []
        self.header_activations = []
        self.power_choosers = 0

    def on_action(self, item):
        self.actions.append(item.action)

    def on_header_activate(self, action):
        self.header_activations.append(action)

    def on_power_chooser(self):
        self.power_choosers += 1

    def begin_hints(self):
        self.hints.append(True)

    def set_hints(self, hints):
        self.pushed_hints.append(hints)

    def end_hints(self):
        self.hints.append(False)


def _surface(qapp, gamepad=None, spy=None, audio_outputs=None,
             gamepad_access_needed=lambda: False):
    from infrastructure.common.qt.overlays.home_header import HomeHeader
    from infrastructure.common.qt.overlays.home_menu_content import CARD_WIDTH
    spy = spy or Spy()
    header = HomeHeader(spy.on_header_activate, CARD_WIDTH)
    surface = HomeSurface(
        gamepad or MagicMock(), MagicMock(),
        FakeVolume(), FakeBrightness(), FakePowerMenu(),
        audio_outputs or FakeAudioOutputs(), header,
        on_action=spy.on_action,
        on_power_chooser=spy.on_power_chooser,
        begin_hints=spy.begin_hints,
        set_hints=spy.set_hints,
        end_hints=spy.end_hints,
        gamepad_access_needed=gamepad_access_needed,
    )
    return surface, spy


class TestMorphState:
    def test_starts_collapsed(self, qapp):
        surface, _ = _surface(qapp)
        assert surface.is_expanded() is False

    def test_expand_then_collapse(self, qapp):
        surface, _ = _surface(qapp)
        surface.expand()
        assert surface.is_expanded() is True
        surface.collapse()
        assert surface.is_expanded() is False

    def test_expand_is_idempotent(self, qapp):
        gp = MagicMock()
        surface, _ = _surface(qapp, gamepad=gp)
        surface.expand()
        surface.expand()
        assert gp.push_handler.call_count == 1   # second expand is a no-op

    def test_request_close_plays_the_close_cue_and_collapses(self, qapp):
        # The one user close (handle / BTN_MODE / B / click-outside) is audible,
        # unlike the silent mechanical collapse it drives.
        from domain.shared.feedback import Cue
        surface, _ = _surface(qapp)
        surface.expand()
        surface.request_close()
        surface._feedback.play.assert_any_call(Cue.POPUP_CLOSE)
        assert surface.is_expanded() is False


class AvailableHud:
    def is_available(self):
        return True

    def is_attached(self, _pid):
        return True

    def level(self):
        return HudLevel(HUD_OFF, 4)


class TestMenuOpeningUnderAParkedMouse:
    @pytest.fixture
    def mouse(self):
        class Mouse:
            rested_at = at = QPoint(960, 540)

            def enters(self, widget):
                enter(widget, at=self.at, resting_at=self.rested_at)
                self.rested_at = self.at

        return Mouse()

    def _open_over_steam(self, surface):
        surface.show_for_context(
            AppTarget(index=0, app_id="steam", name="Steam", is_game=True), True,
            AvailableHud(), on_action=MagicMock(), on_cancel=None, set_hints=None,
            foreground_pid=1)

    def _focused(self, surface):
        zone = surface._content.zones[surface._content.active]
        return zone.items[zone.index].action

    def _card(self, surface, action):
        return next(widget for zone in surface._content.zones
                    for item, widget in zip(zone.items, zone.widgets)
                    if item.action == action)

    def test_over_an_app_the_default_card_keeps_the_focus(self, qapp, mouse):
        surface, _ = _surface(qapp)
        self._open_over_steam(surface)
        mouse.enters(self._card(surface, HUD_LEVEL))
        assert self._focused(surface) == RETURN_TO_APP

    def test_over_an_app_a_moved_mouse_takes_the_focus(self, qapp, mouse):
        surface, _ = _surface(qapp)
        self._open_over_steam(surface)
        mouse.enters(self._card(surface, HUD_LEVEL))
        mouse.at = QPoint(960, 500)
        mouse.enters(self._card(surface, RETURN_TO_DESKTOP))
        assert self._focused(surface) == RETURN_TO_DESKTOP

    def test_on_the_home_view_the_default_card_keeps_the_focus(self, qapp, mouse):
        surface, _ = _surface(qapp)
        surface.expand()
        mouse.enters(self._card(surface, HIDE_DESKTOP))
        assert self._focused(surface) == RETURN_TO_DESKTOP

    def test_on_the_home_view_the_first_move_onto_a_card_takes_the_focus(self, qapp, mouse):
        surface, _ = _surface(qapp)
        surface.expand()
        mouse.at = QPoint(960, 400)
        mouse.enters(self._card(surface, HIDE_DESKTOP))
        assert self._focused(surface) == HIDE_DESKTOP


class TestPadAndHints:
    def test_expand_pushes_handler_and_begins_hints(self, qapp):
        gp = MagicMock()
        surface, spy = _surface(qapp, gamepad=gp)
        surface.expand()
        gp.push_handler.assert_called_once()
        assert spy.hints[0] is True

    def test_collapse_pops_handler_and_ends_hints(self, qapp):
        gp = MagicMock()
        surface, spy = _surface(qapp, gamepad=gp)
        surface.expand()
        surface.collapse()
        gp.pop_handler.assert_called_once()
        assert spy.hints[-1] is False

    def test_collapse_pops_the_same_handler_it_pushed(self, qapp):
        # The focus stack removes by equality (list.remove), and bound methods are
        # equal by (func, instance) — so the popped handler must compare equal to
        # the pushed one, even though each attribute access yields a fresh object.
        gp = MagicMock()
        surface, _ = _surface(qapp, gamepad=gp)
        surface.expand()
        surface.collapse()
        assert (gp.push_handler.call_args.args[0]
                == gp.pop_handler.call_args.args[0])


class TestDispatch:
    def test_select_default_dispatches_return_home_and_collapses(self, qapp):
        # Context 1 opens focused on "Return to Home screen"; A dispatches it.
        surface, spy = _surface(qapp)
        surface.expand()
        surface._content.handle_pad(Event.SELECT)
        assert spy.actions == [RETURN_TO_DESKTOP]
        assert surface.is_expanded() is False

    def test_select_network_in_header_dispatches_and_collapses(self, qapp):
        # Network lives on the header (zone 0) when a header is present, not in the
        # Actions grid; selecting it there dispatches and collapses.
        surface, spy = _surface(qapp)
        surface.expand()
        content = surface._content
        zi, ci = next((zi, ci)
                      for zi, z in enumerate(content.zones)
                      for ci, it in enumerate(z.items) if it.action == NETWORK)
        content.active, content.zones[zi].index = zi, ci
        content.handle_pad(Event.SELECT)
        assert spy.actions == [NETWORK]
        assert surface.is_expanded() is False

    def test_network_not_duplicated_in_actions_grid(self, qapp):
        surface, _ = _surface(qapp)
        surface.expand()
        from domain.menu.home import SectionKind
        actions = next(z for z in surface._content.zones
                       if z.kind == SectionKind.ACTIONS)
        assert all(it.action != NETWORK for it in actions.items)

    def test_up_from_actions_reaches_header(self, qapp):
        # "Up" from the menu's top section must flow into the header (zone 0),
        # landing on its last button — Power.
        surface, spy = _surface(qapp)
        surface.expand()
        content = surface._content
        from domain.menu.home import SectionKind
        # Walk up until we land on the header zone (header ← quick ← actions).
        for _ in range(5):
            if content.zones[content.active].kind == SectionKind.HEADER:
                break
            content.handle_pad(Event.UP)
        assert content.zones[content.active].kind == SectionKind.HEADER
        # Landing on Power, whose hint set advertises Y/Options in addition to
        # the header's left/right navigation.
        from domain.navigation import hints as nav_hints
        assert spy.pushed_hints[-1] is nav_hints.OVERLAY_HEADER_POWER

    def test_header_non_power_button_has_no_options_hint(self, qapp):
        # Network / Notifications have no secondary action, so Y/Options must
        # not be advertised while one of them holds focus.
        surface, spy = _surface(qapp)
        surface.expand()
        content = surface._content
        from domain.menu.home import SectionKind
        from domain.navigation import hints as nav_hints
        for _ in range(5):
            if content.zones[content.active].kind == SectionKind.HEADER:
                break
            content.handle_pad(Event.UP)
        zone = content.zones[content.active]
        zone.index = 0   # Configuration — first of the header's nav items
        content.sync_hints()
        assert spy.pushed_hints[-1] is nav_hints.OVERLAY_HEADER

    def test_section_bumper_into_header_lands_on_power(self, qapp):
        # LB from the default Actions focus steps Actions -> Quick -> Header;
        # entering the header this way must land on Power, same as spatial
        # "up" navigation does.
        surface, spy = _surface(qapp)
        surface.expand()
        content = surface._content
        from domain.menu.home import SectionKind
        from domain.navigation import hints as nav_hints
        content.handle_pad(Event.SECTION_PREV)
        content.handle_pad(Event.SECTION_PREV)
        zone = content.zones[content.active]
        assert zone.kind == SectionKind.HEADER
        assert zone.items[zone.index].action == POWER
        assert spy.pushed_hints[-1] is nav_hints.OVERLAY_HEADER_POWER

    def test_moving_within_header_updates_options_hint(self, qapp):
        # Sliding focus across the header's own buttons (not just entering the
        # zone) must keep the Y/Options hint in sync with whichever one is lit.
        surface, spy = _surface(qapp)
        surface.expand()
        content = surface._content
        from domain.menu.home import SectionKind
        from domain.navigation import hints as nav_hints
        content.handle_pad(Event.SECTION_PREV)
        content.handle_pad(Event.SECTION_PREV)
        assert content.zones[content.active].kind == SectionKind.HEADER
        content.handle_pad(Event.LEFT)   # Power -> Notifications
        assert spy.pushed_hints[-1] is nav_hints.OVERLAY_HEADER
        content.handle_pad(Event.RIGHT)  # Notifications -> Power
        assert spy.pushed_hints[-1] is nav_hints.OVERLAY_HEADER_POWER

    def test_actions_zone_uses_list_hints(self, qapp):
        # The Actions section is a vertical list: its hints navigate up/down only.
        surface, spy = _surface(qapp)
        surface.expand()
        from domain.menu.home import SectionKind
        from domain.navigation import hints as nav_hints
        assert surface._content.zones[surface._content.active].kind == SectionKind.ACTIONS
        assert spy.pushed_hints[-1] is nav_hints.OVERLAY_ACTIONS

    def _focus_header_power(self, content):
        zi, ci = next((zi, ci)
                      for zi, z in enumerate(content.zones)
                      for ci, it in enumerate(z.items) if it.action == POWER)
        content.active, content.zones[zi].index = zi, ci

    def test_power_in_header_A_runs_default_and_collapses(self, qapp):
        # A on the header's Power runs the current default action and collapses the
        # menu — it does not open the chooser (§8; Y opens the chooser).
        surface, spy = _surface(qapp)
        surface.expand()
        content = surface._content
        self._focus_header_power(content)
        content.handle_pad(Event.SELECT)
        assert content._power.activated == 1
        assert spy.power_choosers == 0
        assert spy.actions == []
        assert surface.is_expanded() is False

    def test_power_in_header_X_opens_chooser_and_keeps_menu(self, qapp):
        # Y on the header's Power (the tile-popover button) opens the chooser
        # without running an action or collapsing the menu (it floats over it).
        surface, spy = _surface(qapp)
        surface.expand()
        content = surface._content
        self._focus_header_power(content)
        content.handle_pad(Event.ACTIONS)
        assert spy.power_choosers == 1
        assert content._power.activated == 0
        assert spy.actions == []
        assert surface.is_expanded() is True       # menu stays open behind chooser

    def test_power_not_in_actions_grid(self, qapp):
        surface, _ = _surface(qapp)
        surface.expand()
        from domain.menu.home import SectionKind
        actions = next(z for z in surface._content.zones
                       if z.kind == SectionKind.ACTIONS)
        assert all(it.action != POWER for it in actions.items)

    def test_b_collapses_without_dispatch(self, qapp):
        surface, spy = _surface(qapp)
        surface.expand()
        surface._content.handle_pad(Event.CANCEL)
        assert spy.actions == []
        assert surface.is_expanded() is False


class TestHeaderAsTopBar:
    """The header doubles as the FocusNavigator's top bar in the collapsed Home
    view: "up" from the tiles enters it, A opens Network / Notifications."""

    def _nav_with_header(self):
        from infrastructure.common.qt.overlays.home_header import HomeHeader
        from infrastructure.common.qt.overlays.home_menu_content import CARD_WIDTH
        from domain.navigation.focus_navigator import FocusNavigator
        activated = []
        header = HomeHeader(activated.append, CARD_WIDTH)
        tilebar = MagicMock()
        tilebar.move.return_value = True
        tilebar.current_is_add.return_value = False
        nav = FocusNavigator(tilebar, header, on_tile_menu=MagicMock(),
                             feedback=MagicMock(), gamepad=MagicMock())
        return nav, header, activated

    def test_up_from_tiles_enters_header(self, qapp):
        nav, *_ = self._nav_with_header()
        assert nav.in_tiles is True
        nav.handle_pad(Event.UP)
        assert nav.in_tiles is False

    def test_up_lands_on_power(self, qapp):
        # Entering the header focuses Power (the primary action), not Network.
        nav, _header, activated = self._nav_with_header()
        nav.handle_pad(Event.UP)         # into the header, focus on Power
        nav.handle_pad(Event.SELECT)
        assert activated == [POWER]

    def test_right_from_power_wraps_to_configuration(self, qapp):
        nav, _header, activated = self._nav_with_header()
        nav.handle_pad(Event.UP)
        nav.handle_pad(Event.RIGHT)
        nav.handle_pad(Event.SELECT)
        assert activated == ["configuration"]

    def test_left_then_select_opens_notifications(self, qapp):
        nav, _header, activated = self._nav_with_header()
        nav.handle_pad(Event.UP)         # into the header (Power, index 3)
        nav.handle_pad(Event.LEFT)       # Power → Notifications (index 2)
        nav.handle_pad(Event.SELECT)
        assert activated == ["notifications"]

    def test_power_is_rightmost(self, qapp):
        nav, header, _activated = self._nav_with_header()
        assert header.action_key_at(header.count - 1) == POWER
        assert header.default_index == header.count - 1

    def test_set_power_icon_changes_glyph(self, qapp):
        from infrastructure.common.qt.overlays.home_header import HomeHeader
        from infrastructure.common.qt.overlays.home_menu_content import CARD_WIDTH
        header = HomeHeader(lambda a: None, CARD_WIDTH)
        before = header.power_button().icon().cacheKey()
        header.set_power_icon("fa5s.moon")
        assert header.power_button().icon().cacheKey() != before


class TestOnDemand:
    """Contexts 2/3: the controller drives the surface as a SectionedHomeOverlay —
    mapped expanded on show_for_context, unmapped on hide_overlay."""

    def _show_over_app(self, surface, on_action=None, on_cancel=None):
        surface.show_for_context(
            foreground=AppTarget(index=0, app_id="steam", name="Steam"), foreground_is_game=False,
            hud=FakeHud(),
            on_action=on_action or (lambda i: None),
            on_cancel=on_cancel,
            set_hints=lambda h: None,
        )

    def test_show_for_context_marks_showing(self, qapp):
        surface, _ = _surface(qapp)
        self._show_over_app(surface)
        assert surface.is_showing() is True
        assert surface.isVisible() is True

    def test_hide_overlay_hides_and_emits_closed(self, qapp):
        surface, _ = _surface(qapp)
        closed = []
        surface.on_closed(lambda: closed.append(1))
        self._show_over_app(surface)
        surface.hide_overlay()
        assert surface.is_showing() is False
        assert closed == [1]

    def test_app_action_dispatches_and_hides(self, qapp):
        surface, _ = _surface(qapp)
        dispatched = []
        self._show_over_app(surface, on_action=dispatched.append)
        # Opens pre-focused on "Return to {app}"; A dispatches it and hides.
        surface._content.handle_pad(Event.SELECT)
        assert [i.action for i in dispatched] == [RETURN_TO_APP]
        assert surface.is_showing() is False

    def test_cancel_invokes_on_cancel_and_hides(self, qapp):
        # B over an app runs the controller's on_cancel (return to the app) and
        # tears down the on-demand overlay.
        cancelled = []
        surface, _ = _surface(qapp)
        self._show_over_app(surface, on_cancel=lambda: cancelled.append(1))
        surface._content.handle_pad(Event.CANCEL)
        assert cancelled == [1]
        assert surface.is_showing() is False

    @pytest.mark.parametrize("close", ["request_close", "hide_overlay", "collapse_immediately"])
    def test_closing_gives_the_keyboard_up_once(self, qapp, close):
        surface, _ = _surface(qapp)
        self._show_over_app(surface)
        with patch.object(top_surface.in_use(), "take_keyboard") as take, \
             patch.object(top_surface.in_use(), "give_up_keyboard") as give_up:
            surface.take_keyboard()
            take.assert_called_once_with(surface)
            getattr(surface, close)()
            give_up.assert_called_once_with(surface)

    @pytest.mark.parametrize("follows", [True, False])
    def test_over_an_app_it_takes_the_keyboard_only_where_the_pad_follows_the_focus(
            self, qapp, follows):
        surface, _ = _surface(qapp)
        with patch.object(top_surface.in_use(), "pad_follows_focus", follows), \
             patch.object(top_surface.in_use(), "take_keyboard") as take:
            self._show_over_app(surface)
        assert take.call_count == int(follows)

    def test_a_menu_without_the_keyboard_has_none_to_give_up(self, qapp):
        surface, _ = _surface(qapp)
        self._show_over_app(surface)
        with patch.object(top_surface.in_use(), "give_up_keyboard") as give_up:
            surface.request_close()
        give_up.assert_not_called()

    def _focus_hud_slider(self, surface, hud):
        from domain.menu.home import SectionKind
        surface.show_for_context(
            foreground=AppTarget(index=0, app_id="game", name="Game"), foreground_is_game=True,
            hud=hud, on_action=lambda i: None, on_cancel=None, set_hints=lambda h: None,
        )
        content = surface._content
        content.active = next(zi for zi, z in enumerate(content.zones)
                              if z.kind == SectionKind.HUD)
        return content

    def test_hud_slider_steps_the_level_and_keeps_the_menu_open(self, qapp):
        surface, _ = _surface(qapp)
        hud = FakeHud(available=True, level=2)
        content = self._focus_hud_slider(surface, hud)
        content.handle_pad(Event.RIGHT)
        assert hud.current.value == 3
        content.handle_pad(Event.LEFT)
        content.handle_pad(Event.LEFT)
        content.handle_pad(Event.LEFT)
        assert hud.current.value == HUD_OFF
        assert surface.is_showing() is True

    def test_hud_slider_stops_at_off(self, qapp):
        surface, _ = _surface(qapp)
        hud = FakeHud(available=True, level=HUD_OFF)
        content = self._focus_hud_slider(surface, hud)
        content.handle_pad(Event.LEFT)
        assert hud.current.value == HUD_OFF

    def test_select_on_hud_slider_dispatches_nothing(self, qapp):
        surface, _ = _surface(qapp)
        dispatched = []
        hud = FakeHud(available=True, level=2)
        content = self._focus_hud_slider(surface, hud)
        surface._content._on_action = dispatched.append
        content.handle_pad(Event.SELECT)
        assert dispatched == []
        assert surface.is_showing() is True

    def test_minimized_focuses_hide_desktop(self, qapp):
        # Over a minimized Kasual the surface opens focused on "Minimize"'s
        # counterpart — HIDE_DESKTOP is the restore entry, pre-focused so A
        # brings the Desktop back.
        from domain.menu.home import SectionKind
        surface, _ = _surface(qapp)
        surface.show_for_context(
            foreground=None, foreground_is_game=False, hud=FakeHud(),
            on_action=lambda i: None, on_cancel=None, set_hints=lambda h: None,
            desktop_minimized=True,
        )
        content = surface._content
        zone = content.zones[content.active]
        assert zone.kind == SectionKind.ACTIONS
        assert zone.items[zone.index].action == "hide_desktop"

    def test_x_on_non_power_card_hides_like_cancel(self, qapp):
        # Y (the tile-popover button) on anything but Power dismisses the overlay
        # the same way B does — over an app it runs on_cancel and hides.
        cancelled = []
        surface, _ = _surface(qapp)
        self._show_over_app(surface, on_cancel=lambda: cancelled.append(1))
        # Pre-focus is "Return to {app}" (not Power), so Y dismisses.
        surface._content.handle_pad(Event.ACTIONS)
        assert cancelled == [1]
        assert surface.is_showing() is False

    def test_dispose_is_noop(self, qapp):
        surface, _ = _surface(qapp)
        surface.dispose()        # persistent surface — must not raise or delete
        self._show_over_app(surface)
        assert surface.is_showing() is True

    def test_return_to_desktop_tears_down_the_on_demand_overlay(self, qapp):
        # The reported bug: picking "Return to Home screen" over an app must close
        # the on-demand overlay, not leave its (stale) app-context menu mapped.
        surface, _ = _surface(qapp)
        dispatched = []
        self._show_over_app(surface, on_action=dispatched.append)
        # Focus the "Return to Home screen" card and activate it.
        content = surface._content
        zi, ci = next((zi, ci)
                      for zi, z in enumerate(content.zones)
                      for ci, it in enumerate(z.items)
                      if it.action == RETURN_TO_DESKTOP)
        content.active, content.zones[zi].index = zi, ci
        content.handle_pad(Event.SELECT)
        assert [i.action for i in dispatched] == [RETURN_TO_DESKTOP]
        assert surface.is_showing() is False        # overlay torn down, not left up
        assert surface._panel.maximumHeight() == 0  # collapsed, not the expanded menu

    def test_dismiss_closes_the_live_mode_regardless_of_wiring(self, qapp):
        # request_hide is wired to dismiss() in both contexts; it must close the
        # mode that is actually open. On-demand → hidden.
        surface, _ = _surface(qapp)
        self._show_over_app(surface)
        surface.dismiss()
        assert surface.is_showing() is False
        # Context 1 morph → collapsed.
        surface.expand()
        surface.dismiss()
        assert surface.is_expanded() is False

    def test_collapse_immediately_reclaims_a_stale_on_demand_overlay(self, qapp):
        # The Desktop's visibility sync calls this to reclaim an on-demand overlay
        # left mapped when the Desktop comes forward (belt-and-suspenders for the
        # bug above).
        gp = MagicMock()
        surface, _ = _surface(qapp, gamepad=gp)
        self._show_over_app(surface)
        surface.collapse_immediately()
        assert surface.is_showing() is False
        assert surface._panel.maximumHeight() == 0
        gp.pop_handler.assert_called_once()


class TestOutsideClick:
    """A press on the bare surface outside the open menu dismisses it, in either
    context; the header and panel keep their own clicks."""

    @staticmethod
    def _press(surface, pos):
        from PyQt6.QtCore import QPointF
        from PyQt6.QtGui import QMouseEvent
        surface.mousePressEvent(QMouseEvent(
            QMouseEvent.Type.MouseButtonPress, QPointF(pos), QPointF(pos),
            Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier))

    def _laid_out(self, qapp):
        surface, spy = _surface(qapp)
        surface.setFixedWidth(1920)
        surface.show()
        qapp.processEvents()
        return surface, spy

    def test_click_outside_collapses_context_1(self, qapp):
        from PyQt6.QtCore import QPoint
        surface, _ = self._laid_out(qapp)
        surface.expand()
        self._press(surface, QPoint(5, surface.height() - 5))   # bottom-left corner
        assert surface.is_expanded() is False

    def test_click_outside_hides_on_demand_overlay_and_runs_on_cancel(self, qapp):
        from PyQt6.QtCore import QPoint
        cancelled = []
        surface, _ = self._laid_out(qapp)
        surface.show_for_context(
            foreground=AppTarget(index=0, app_id="steam", name="Steam"), foreground_is_game=False,
            hud=FakeHud(), on_action=lambda i: None,
            on_cancel=lambda: cancelled.append(1), set_hints=lambda h: None)
        self._press(surface, QPoint(5, surface.height() - 5))
        assert surface.is_showing() is False
        assert cancelled == [1]   # same path as B: returns to the app

    def test_click_on_header_keeps_menu_open(self, qapp):
        surface, _ = self._laid_out(qapp)
        surface.expand()
        self._press(surface, surface.header.geometry().center())
        assert surface.is_expanded() is True

    def test_click_on_panel_keeps_menu_open(self, qapp):
        from infrastructure.common.qt.desktop.home_surface import MORPH_MS
        surface, _ = self._laid_out(qapp)
        surface.expand()
        surface._anim.setCurrentTime(MORPH_MS)   # finish the morph so the panel has height
        qapp.processEvents()
        self._press(surface, surface._panel.geometry().center())
        assert surface.is_expanded() is True

    def test_click_while_collapsed_does_nothing(self, qapp):
        from PyQt6.QtCore import QPoint
        surface, _ = self._laid_out(qapp)
        self._press(surface, QPoint(5, surface.height() - 5))
        assert surface.is_expanded() is False   # no crash, stays collapsed


class FakeHud:
    def __init__(self, available=False, level=2):
        self._available = available
        self.current = HudLevel(level, 4)

    def is_available(self): return self._available
    def is_attached(self, pid): return True
    def level(self): return self.current
    def set_level(self, level): self.current = level


class TestStatusHeader:
    def test_network_and_badge_setters_do_not_crash(self, qapp):
        surface, _ = _surface(qapp)
        surface.set_network_icon("fa5s.wifi")
        surface.set_notification_badge(3)
        surface.set_notification_badge(0)

    def test_collapse_immediately_from_expanded_resets(self, qapp):
        gp = MagicMock()
        surface, _ = _surface(qapp, gamepad=gp)
        surface.expand()
        surface.collapse_immediately()
        assert surface.is_expanded() is False
        gp.pop_handler.assert_called_once()


class TestGrabHandle:
    """The mouse path into the menu (§8): a discreet pull at the bottom of the
    header pill that clicks open/closed and lifts to the accent on header hover."""

    def _header(self):
        from infrastructure.common.qt.overlays.home_header import HomeHeader
        from infrastructure.common.qt.overlays.home_menu_content import CARD_WIDTH
        return HomeHeader(lambda a: None, CARD_WIDTH)

    def test_handle_click_requests_toggle(self, qapp):
        header = self._header()
        fired = []
        header.toggle_requested.connect(lambda: fired.append(True))
        header._handle.clicked.emit()
        assert fired == [True]

    def test_handle_sits_within_the_header(self, qapp):
        header = self._header()
        header.resize(header.sizeHint())
        assert header.rect().contains(header._handle.geometry())

    def test_hover_lifts_the_handle_and_leave_dims_it(self, qapp):
        header = self._header()
        header._handle.set_prominent(True)
        assert header._handle._prominent is True
        header._handle.set_prominent(False)
        assert header._handle._prominent is False


class TestGrabHandleDocking:
    """The pull rides the bottom edge of whatever the pill currently is."""

    def _laid_out(self, qapp):
        surface, _ = _surface(qapp)
        surface.setFixedWidth(1920)
        surface.show()
        qapp.processEvents()
        return surface, surface.header.grab_handle()

    def _finish_morph(self, surface, qapp):
        from infrastructure.common.qt.desktop.home_surface import MORPH_MS
        surface._anim.setCurrentTime(MORPH_MS)
        qapp.processEvents()

    def test_collapsed_handle_sits_on_the_header(self, qapp):
        surface, handle = self._laid_out(qapp)
        assert handle.parentWidget() is surface.header
        assert surface.header.rect().contains(handle.geometry())

    def test_expanded_handle_rides_the_panel_bottom(self, qapp):
        surface, handle = self._laid_out(qapp)
        surface.expand()
        self._finish_morph(surface, qapp)
        assert handle.parentWidget() is surface
        panel = surface._panel.geometry()
        assert panel.contains(handle.geometry())
        assert panel.bottom() - handle.geometry().bottom() < 10

    def test_handle_returns_to_the_header_only_once_the_morph_ends(self, qapp):
        surface, handle = self._laid_out(qapp)
        surface.expand()
        self._finish_morph(surface, qapp)
        surface.collapse()
        assert handle.parentWidget() is surface   # still riding the closing panel
        surface._settle_collapsed()
        assert handle.parentWidget() is surface.header

    def test_reopening_inside_the_morph_keeps_the_pill_fused(self, qapp):
        surface, handle = self._laid_out(qapp)
        surface.expand()
        surface.collapse()
        surface.expand()
        surface._settle_collapsed()   # the stale timer the collapse left behind
        assert handle.parentWidget() is surface

    def test_on_demand_open_and_close_move_the_handle(self, qapp):
        surface, handle = self._laid_out(qapp)
        surface.show_for_context(
            foreground=None, foreground_is_game=False, hud=FakeHud(),
            on_action=lambda i: None, on_cancel=None, set_hints=lambda h: None)
        qapp.processEvents()
        assert handle.parentWidget() is surface
        surface.hide_overlay()
        assert handle.parentWidget() is surface.header

    def test_collapse_immediately_takes_the_handle_back(self, qapp):
        surface, handle = self._laid_out(qapp)
        surface.expand()
        self._finish_morph(surface, qapp)
        surface.collapse_immediately()
        assert handle.parentWidget() is surface.header
        assert surface.header.rect().contains(handle.geometry())

    def test_handle_keeps_the_accent_until_it_lands(self, qapp):
        # The accent tracks the fused pill, not the close request: the handle is
        # still riding the shrinking panel while the morph runs.
        surface, handle = self._laid_out(qapp)
        surface.expand()
        assert handle._focused is True
        surface.collapse()
        assert handle._focused is True
        surface._settle_collapsed()
        assert handle._focused is False


class TestPillShape:
    """Header and menu read as one rounded rect, however far the menu is unfolded."""

    @pytest.fixture
    def surface(self, qapp):
        surface, _ = _surface(qapp)
        surface.setFixedWidth(1920)
        surface.show()
        qapp.processEvents()
        return surface

    def _morph_to(self, surface, qapp, elapsed_ms):
        surface._anim.pause()
        surface._anim.setCurrentTime(elapsed_ms)
        qapp.processEvents()

    def _assert_one_rounded_rect(self, surface):
        image = QImage(surface.size(), QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        surface.clearMask()
        surface.render(image)
        pill = surface._pill_rect()
        for corner in (pill.topLeft(), pill.topRight(), pill.bottomLeft(), pill.bottomRight()):
            assert image.pixelColor(corner).alpha() == 0
        for edge in (QPoint(pill.center().x(), pill.top()), QPoint(pill.left(), pill.center().y())):
            assert image.pixelColor(edge).alpha() > 0
        seam = surface.header.geometry().bottom()
        if pill.bottom() > seam:
            past_the_corner = pill.left() + styles.shapes().pill_radius + 1
            assert image.pixelColor(past_the_corner, seam) == image.pixelColor(past_the_corner, seam + 1)

    def test_collapsed(self, surface):
        self._assert_one_rounded_rect(surface)

    @pytest.mark.parametrize("elapsed_ms", [0, 5, 20, 60, 120, 179])
    def test_while_opening_and_closing(self, surface, qapp, elapsed_ms):
        surface.expand()
        self._morph_to(surface, qapp, elapsed_ms)
        self._assert_one_rounded_rect(surface)
        surface._anim.resume()
        surface._anim.setCurrentTime(MORPH_MS)
        surface.collapse()
        self._morph_to(surface, qapp, elapsed_ms)
        self._assert_one_rounded_rect(surface)

    def test_snapped_back(self, surface, qapp):
        surface.expand()
        self._morph_to(surface, qapp, 60)
        surface.collapse_immediately()
        self._assert_one_rounded_rect(surface)
        assert surface._ground.geometry() == surface.header.geometry()


class _ShownWindows(QObject):
    def __init__(self):
        super().__init__()
        self.labels: list[str] = []

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show and isinstance(obj, QLabel) and obj.isWindow():
            self.labels.append(obj.text())
        return False


class TestActiveAudioOutput:
    SPEAKERS = AudioOutput("usb:speaker", "Speakers – USB Audio")

    def _output_name(self, qapp, qtbot, audio_outputs):
        surface, _ = _surface(qapp, audio_outputs=audio_outputs)
        surface.expand()
        label = surface._content._output_name
        qtbot.waitUntil(lambda: surface._content._last_output_name is not None
                        or audio_outputs.active() is None, timeout=1000)
        qapp.processEvents()
        return label

    def test_names_the_active_output_under_the_volume_slider(self, qapp, qtbot):
        label = self._output_name(
            qapp, qtbot, FakeAudioOutputs([self.SPEAKERS], active="usb:speaker"))
        assert label.text() == "Speakers – USB Audio"
        assert not label.isHidden()

    def test_hides_the_name_when_no_output_is_known(self, qapp, qtbot):
        label = self._output_name(qapp, qtbot, FakeAudioOutputs())
        assert label.isHidden()

    def test_a_known_name_never_shows_as_a_window_of_its_own(self, qapp, qtbot):
        audio_outputs = FakeAudioOutputs([self.SPEAKERS], active="usb:speaker")
        surface, _ = _surface(qapp, audio_outputs=audio_outputs)
        surface.expand()
        qtbot.waitUntil(lambda: surface._content._last_output_name is not None, timeout=1000)
        surface.collapse_immediately()
        shown_as_windows = _ShownWindows()
        qapp.installEventFilter(shown_as_windows)
        try:
            surface.expand()
        finally:
            qapp.removeEventFilter(shown_as_windows)
        assert shown_as_windows.labels == []


class TestGamepadAccessCard:
    def _offered(self, surface):
        surface.expand()
        offered = any(item.action == GAMEPAD_ACCESS
                      for zone in surface._content.zones for item in zone.items)
        surface.collapse()
        return offered

    def test_follows_the_access_state_on_every_open(self, qapp):
        missing = [True]
        surface, _ = _surface(qapp, gamepad_access_needed=lambda: missing[0])
        assert self._offered(surface)
        missing[0] = False
        assert not self._offered(surface)


@pytest.mark.parametrize("height", [58, 70])
def test_a_menu_entry_is_a_capsule_at_whatever_height_it_is_given(qapp, height):
    surface, _ = _surface(qapp)
    surface.expand()
    card = surface._content.zones[-1].widgets[0]
    card.resize(300, height)
    qapp.sendEvent(card, QResizeEvent(card.size(), card.size()))
    assert f"border-radius: {height // 2}px" in card.styleSheet()


class TestGelMenu:
    @pytest.fixture(autouse=True)
    def gel(self):
        from infrastructure.common.qt.ui import effects
        effects.wear("gel")
        yield
        effects.wear("none")

    @pytest.fixture
    def surface(self, qapp, qtbot):
        surface, _ = _surface(qapp)
        surface.setFixedWidth(1920)
        surface.show()
        yield surface
        surface.hide()

    @staticmethod
    def _over_an_app(surface):
        surface.show_for_context(
            foreground=AppTarget(index=0, app_id="steam", name="Steam"), foreground_is_game=False,
            hud=FakeHud(), on_action=lambda i: None, on_cancel=None, set_hints=None)

    def test_the_menu_springs_open_past_its_height_and_settles(self, surface, qtbot):
        heights = []
        surface._unfold.valueChanged.connect(lambda _p: heights.append(surface._panel.maximumHeight()))
        surface.expand()
        qtbot.waitUntil(lambda: surface._panel.maximumHeight() == CONTENT_H, timeout=3000)
        settled = surface._panel.sizeHint().height()
        assert max(heights) > settled
        assert surface._panel.height() == settled

    def test_an_open_menu_wears_no_effect_that_would_hide_wobbling_cards(self, surface, qtbot):
        surface.expand()
        assert surface._opacity.isEnabled()
        qtbot.waitUntil(lambda: not surface._opacity.isEnabled(), timeout=3000)

    def test_a_menu_over_an_app_folds_before_it_leaves_the_screen(self, surface, qtbot):
        closed = []
        surface.closed.connect(lambda: closed.append(True))
        self._over_an_app(surface)
        qtbot.wait(50)
        surface.hide_overlay()
        assert closed == [True] and surface.is_leaving() and surface.isVisible()
        qtbot.waitUntil(lambda: not surface.isVisible(), timeout=3000)

    def test_the_desktop_coming_up_keeps_the_folding_menu_on_screen(self, surface, qtbot):
        self._over_an_app(surface)
        surface.hide_overlay()
        surface.show_collapsed()
        qtbot.wait(400)
        assert surface.is_on_screen() and surface._panel.height() == 0

    def test_a_menu_reopened_while_folding_stays(self, surface, qtbot):
        self._over_an_app(surface)
        surface.hide_overlay()
        self._over_an_app(surface)
        qtbot.wait(900)
        assert surface.is_showing() and surface._panel.height() > 100

    def test_the_unfolding_menu_reveals_its_content_without_squashing_it(self, surface, qtbot):
        heights = []
        surface._unfold.valueChanged.connect(lambda _p: heights.append(
            (surface._content.height(), surface._content.sizeHint().height())))
        surface.expand()
        qtbot.waitUntil(lambda: surface._panel.maximumHeight() == CONTENT_H, timeout=3000)
        assert all(shown >= natural for shown, natural in heights[3:])


class TestDesktopBarClearance:
    @pytest.mark.parametrize(("scale", "margin"), [(1.0, 32), (2.0, 16), (0.8, 40)])
    def test_the_header_sits_below_the_desktops_top_bar(self, qapp, scale, margin):
        with patch("infrastructure.common.qt.ui.top_surface.kasual_desktop_scale_on", return_value=scale):
            surface, _ = _surface(qapp)
        surface.layout().activate()
        assert surface._header.geometry().top() == margin

    def test_the_surface_moved_to_a_differently_scaled_screen_rebuilds_its_clearance(self, qapp):
        with patch("infrastructure.common.qt.ui.top_surface.kasual_desktop_scale_on", return_value=1.0):
            surface, _ = _surface(qapp)
        before = surface.height()
        with patch("infrastructure.common.qt.ui.top_surface.kasual_desktop_scale_on", return_value=2.0):
            surface.position_at_top()
        surface.layout().activate()
        assert (before - surface.height(), surface._header.geometry().top()) == (32, 16)
