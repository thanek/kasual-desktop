"""
Testy cyklu życia Desktop: pause().
"""

from unittest.mock import MagicMock

import pytest

from domain.catalog.app import App
from domain.catalog.catalog import AppCatalog
from domain.input.vocabulary import Trigger
from domain.menu.palette import TILE_COLORS


class _NoWallpaper:
    """SystemWallpaper port returning nothing — Desktop paints the fallback."""

    def current(self):
        return None


class _FakeVolume:
    """VolumeControl port — no pactl I/O."""

    def get(self):
        return 50

    def set(self, percent):
        pass


class _FakeBrightness:
    """BrightnessControl port — no backend I/O."""

    def get(self):
        return 70

    def set(self, percent):
        pass


class _FakePower:
    """PowerControl port — no systemctl I/O."""

    def suspend(self): ...
    def reboot(self): ...
    def poweroff(self): ...


class _FakeScheduler:
    """Scheduler port — fires nothing (no QTimer)."""

    def call_later(self, delay_ms, callback):
        pass


def _make_desktop(mock_gamepad, apps=None, wallpaper=None):
    """Tworzy Desktop z minimalnym zestawem mocków."""
    wm = MagicMock()
    wm.on_windows_updated = MagicMock()
    wm.refresh_now = MagicMock()

    from infrastructure.common.qt.desktop import build_desktop
    from infrastructure.linux.catalog.app_manager import AppManager
    from domain.notifications.center import NotificationCenter
    from domain.notifications.popups import UncontrolledPopups
    return build_desktop(
        apps=AppCatalog(tuple(apps or ())), gamepad=mock_gamepad, window_manager=wm,
        wallpaper=wallpaper or _NoWallpaper(), feedback=MagicMock(),
        volume=_FakeVolume(), brightness=_FakeBrightness(),
        power=_FakePower(), scheduler=_FakeScheduler(),
        process_manager=AppManager(), notifications=NotificationCenter(),
        notification_popups=UncontrolledPopups(),
        network_control=MagicMock(),
        displays=MagicMock(),
        audio_outputs=MagicMock(),
        audio_output=MagicMock(),
        order_store=MagicMock(),
        settings_store=MagicMock(),
        app_pinning=MagicMock(),
    )


# ── animated wallpaper ────────────────────────────────────────────────────────

class _SwitchableWallpaper:
    def __init__(self):
        from domain.appearance.palette import NIGHT_SKY
        from domain.appearance.wallpaper import Animation, AnimatedWallpaper
        self.worn = AnimatedWallpaper(Animation.DRIFTING_LIGHTS, NIGHT_SKY, None)

    def current(self):
        return self.worn


class _FakeBackdrop:
    def __init__(self):
        self.playing = False
        self.closed = False

    def play(self):
        self.playing = True

    def pause(self):
        self.playing = False

    def close(self):
        self.closed = True


class TestAnimatedWallpaper:
    @pytest.fixture
    def backdrops(self, monkeypatch):
        made = []

        def build(_wallpaper, _size, _show_frame):
            made.append(_FakeBackdrop())
            return made[-1]
        monkeypatch.setattr("infrastructure.common.qt.desktop.desktop.animated_backdrop", build)
        return made

    def test_plays_only_while_the_desktop_is_in_front(self, mock_gamepad, backdrops):
        desktop = _make_desktop(mock_gamepad, wallpaper=_SwitchableWallpaper())
        assert not backdrops[0].playing
        desktop.show_fullscreen()
        assert backdrops[0].playing
        desktop.withdraw_view()
        assert not backdrops[0].playing

    def test_a_still_wallpaper_puts_the_animation_away(self, mock_gamepad, backdrops):
        wallpaper = _SwitchableWallpaper()
        desktop = _make_desktop(mock_gamepad, wallpaper=wallpaper)
        wallpaper.worn = None
        desktop.wear_wallpaper()
        assert backdrops[0].closed
        assert len(backdrops) == 1


# ── pause() ───────────────────────────────────────────────────────────────────

class TestPause:
    def test_pause_pops_handler(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad)
        mock_gamepad.push_handler(desktop._handle_pad)
        desktop.pause()
        assert desktop._handle_pad not in mock_gamepad._stack

    def test_pause_hides_widget(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad)
        desktop.show()
        desktop.pause()
        assert not desktop.isVisible()


# ── withdraw() (controller gone) ──────────────────────────────────────────────

class TestWithdraw:
    """The Home chrome lives on its own surfaces, so unmapping the Desktop widget
    alone leaves the header and hint bar floating over the DE with nothing left to
    drive them."""

    def test_withdraw_takes_the_chrome_down(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad)
        desktop.show_fullscreen()
        assert desktop._hintbar.isVisible()

        desktop.withdraw()

        assert not desktop.isVisible()
        assert not desktop._hintbar.isVisible()


# ── Unpin confirmation ──────────────────────────────────────────────────────────

class TestUnpinConfirmation:
    """Unpin is gated by a ConfirmDialog (like closing an app): the .desktop is
    only deleted once the user confirms."""

    def _unpin_item(self):
        from domain.catalog.target import AppTarget
        from domain.menu.entry import UNPIN
        from domain.menu.item import MenuItem
        target = AppTarget(index=0, app_id="konsole", name="Konsole")
        return MenuItem(label="Unpin", action=UNPIN, target=target)

    def test_unpin_opens_confirm_without_deleting(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad)
        desktop._tile_menu.dispatch(self._unpin_item())
        assert desktop._dialogs._confirm_dialog is not None
        desktop._tile_menu._pinner._pinning.unpin.assert_not_called()

    def test_confirm_performs_unpin(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad)
        desktop._tile_menu.dispatch(self._unpin_item())
        desktop._dialogs._confirm_dialog._handle_pad("select")   # "Yes" focused by default
        desktop._tile_menu._pinner._pinning.unpin.assert_called_once_with(0)

    def test_cancel_leaves_tile_alone(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad)
        desktop._tile_menu.dispatch(self._unpin_item())
        desktop._dialogs._confirm_dialog._handle_pad("cancel")
        desktop._tile_menu._pinner._pinning.unpin.assert_not_called()


# ── on_app_finished (via AppLifecycle) ──────────────────────────────────────────

class TestOnAppFinished:
    """
    AppLifecycle.on_app_finished powinien pokazać desktop tylko gdy jest
    niewidoczny (crash / samodzielne zamknięcie). Gdy użytkownik potwierdził
    zamknięcie, desktop jest już widoczny i nie powinien być pokazywany ponownie.

    Test integracyjny przez prawdziwy Desktop (DesktopView) + koordynator.
    """

    def test_shows_desktop_when_not_visible(self, mock_gamepad):
        """App zakończyła się sama — desktop niewidoczny → powinien się pokazać."""
        desktop = _make_desktop(mock_gamepad)
        mock_gamepad._connected = True
        assert not desktop.isVisible()

        desktop._lifecycle.on_app_finished(0)

        assert desktop.isVisible()
        assert desktop._handle_pad in mock_gamepad._stack

    def test_stays_off_screen_without_a_controller(self, mock_gamepad):
        """Pad odłączony w trakcie gry: gdy gra się kończy, desktop nie ma czym
        być sterowany, więc nie wolno mu wskoczyć na ekran — wróci, gdy wróci pad."""
        desktop = _make_desktop(mock_gamepad)
        mock_gamepad._connected = False

        desktop._lifecycle.on_app_finished(0)

        assert not desktop.isVisible()
        # Input control is still restored, so a reconnect surfaces it ready to drive.
        assert desktop._handle_pad in mock_gamepad._stack

    def test_does_not_push_handler_again_when_already_visible(self, mock_gamepad):
        """Użytkownik potwierdził zamknięcie — desktop już widoczny, handler już w stosie."""
        desktop = _make_desktop(mock_gamepad)
        mock_gamepad.push_handler(desktop._handle_pad)
        desktop.showFullScreen()

        handlers_before = list(mock_gamepad._stack)
        desktop._lifecycle.on_app_finished(0)

        # handler nie powinien być dodany po raz drugi (push jest idempotentny,
        # ale liczymy, że liczba handlerów nie rośnie)
        assert list(mock_gamepad._stack) == handlers_before


# ── Tile settings ───────────────────────────────────────────────────────────────

class TestTileSettings:
    def _desktop_with_open_settings(self, mock_gamepad):
        desktop = _make_desktop(
            mock_gamepad, apps=[App(name="Netflix", command="vod", color="#e50914")])
        desktop._dialogs.show_tile_settings()
        return desktop

    def _pick_first_swatch(self, settings):
        settings._handle_pad("section_next")
        settings._handle_pad("select")
        settings.picker._handle_pad("select")

    def test_color_picked_then_closed_with_b_stays(self, mock_gamepad):
        desktop = self._desktop_with_open_settings(mock_gamepad)
        settings = desktop._dialogs._tile_settings
        self._pick_first_swatch(settings)
        settings._handle_pad("cancel")
        desktop._dialogs._tile_settings_editor._store.set_color.assert_called_once_with(
            0, TILE_COLORS[0])
        assert desktop._apps[0].color == TILE_COLORS[0]
        assert desktop._tilebar._tiles[0]._color == TILE_COLORS[0]

    def test_trigger_picked_then_closed_with_b_stays(self, mock_gamepad):
        desktop = self._desktop_with_open_settings(mock_gamepad)
        settings = desktop._dialogs._tile_settings
        settings._handle_pad("right")
        settings._handle_pad("cancel")
        desktop._dialogs._tile_settings_editor._store.set_recall_trigger.assert_called_once_with(
            0, Trigger.HOLD_1S)
        assert desktop._apps[0].recall_menu_trigger == Trigger.HOLD_1S

    def test_can_be_reopened_after_closing(self, mock_gamepad):
        desktop = self._desktop_with_open_settings(mock_gamepad)
        desktop._dialogs._tile_settings._handle_pad("cancel")
        assert desktop._dialogs._tile_settings is None
        desktop._dialogs.show_tile_settings()
        assert desktop._dialogs._tile_settings is not None


# ── Questions over the Configuration ───────────────────────────────────────────

class TestQuestionOverTheConfiguration:
    def test_declining_brings_back_the_configurations_hints(self, mock_gamepad):
        from domain.navigation import hints
        desktop = _make_desktop(mock_gamepad)
        desktop.open_configuration_overlay()
        shown = []
        desktop._hintbar.show_hints = shown.append
        desktop.show_confirm("Restart?", lambda: None)
        desktop._dialogs._confirm_dialog._handle_pad("cancel")
        assert shown[-1] is hints.CONFIGURATION_SECTIONS

    def test_hints_changed_under_the_question_wait_for_it_to_go(self, mock_gamepad):
        from domain.navigation import hints
        desktop = _make_desktop(mock_gamepad)
        desktop.open_configuration_overlay()
        shown = []
        desktop._hintbar.show_hints = shown.append
        desktop.show_confirm("Restart?", lambda: None)
        desktop._dialogs.show_overlay_hints(hints.CONFIGURATION)
        assert hints.CONFIGURATION not in shown
        desktop._dialogs._confirm_dialog._handle_pad("cancel")
        assert shown[-1] is hints.CONFIGURATION
