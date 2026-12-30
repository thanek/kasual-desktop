from dataclasses import replace
from unittest.mock import MagicMock

import pytest
from PyQt6.QtGui import QColor, QImage

from domain.appearance.settings import SettingsPlace
from domain.appearance.wallpaper import Animation
from domain.catalog.app import App
from domain.catalog.catalog import AppCatalog
from domain.catalog.target import AppTarget
from domain.input.vocabulary import GlobalTrigger, Trigger
from domain.menu.entry import SETTINGS, UNPIN
from domain.menu.item import MenuItem
from domain.menu.palette import TILE_COLORS
from domain.navigation import hints
from infrastructure.linux.catalog.app_manager import AppManager
from infrastructure.common.qt.desktop.surface import PlainSurface


class _NoWallpaper:
    def current(self):
        return None


class _FakeVolume:
    def get(self):
        return 50

    def set(self, percent):
        pass


class _FakeBrightness:
    def get(self):
        return 70

    def set(self, percent):
        pass


class _FakePower:
    def suspend(self): ...
    def reboot(self): ...
    def poweroff(self): ...


class _FakeScheduler:
    def call_later(self, delay_ms, callback):
        pass


class _FakePinning:
    def __init__(self):
        self.unpinned = []

    def pin(self, window_id):
        return None

    def unpin(self, index):
        self.unpinned.append(index)


class _FakeTileSettingsStore:
    def __init__(self):
        self.saved = []

    def save(self, index, changes):
        self.saved.append((index, changes))


class _FinishingApps(AppManager):
    def __init__(self):
        super().__init__()
        self._finish_handlers = []

    def on_finished(self, handler):
        self._finish_handlers.append(handler)
        return lambda: self._finish_handlers.remove(handler)

    def finish(self, app_id):
        from domain.lifecycle.app_events import AppFinished
        for handler in list(self._finish_handlers):
            handler(AppFinished(app_id))


def _make_desktop(mock_gamepad, apps=None, wallpaper=None, pinning=None,
                  tile_settings=None, process_manager=None, surface=None, background_sound=None,
                  app_adder=None):
    wm = MagicMock()

    from infrastructure.common.qt.desktop import TileStores, build_desktop
    from domain.notifications.center import NotificationCenter
    from domain.notifications.popups import UncontrolledPopups
    return build_desktop(
        apps=AppCatalog(tuple(apps or ())), gamepad=mock_gamepad, window_manager=wm,
        wallpaper=wallpaper or _NoWallpaper(), feedback=MagicMock(),
        volume=_FakeVolume(), brightness=_FakeBrightness(),
        power=_FakePower(), scheduler=_FakeScheduler(),
        process_manager=process_manager or AppManager(),
        notifications=NotificationCenter(),
        notification_popups=UncontrolledPopups(),
        network_control=MagicMock(),
        displays=MagicMock(),
        audio_outputs=MagicMock(),
        audio_output=MagicMock(),
        tile_stores=TileStores(order=MagicMock(), settings=tile_settings or MagicMock(),
                               pinning=pinning or MagicMock()),
        surface=surface,
        background_sound=background_sound,
        app_adder=app_adder,
    )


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


@pytest.fixture
def backdrops(monkeypatch):
    made = []

    def build(_wallpaper, _size, _show_frame):
        made.append(_FakeBackdrop())
        return made[-1]
    monkeypatch.setattr("infrastructure.common.qt.desktop.desktop.animated_backdrop", build)
    return made


class TestAnimatedWallpaper:
    def test_plays_only_while_the_desktop_is_in_front(self, mock_gamepad, backdrops):
        desktop = _make_desktop(mock_gamepad, wallpaper=_SwitchableWallpaper())
        assert not backdrops[0].playing
        desktop.show_fullscreen()
        assert backdrops[0].playing
        desktop.withdraw_view()
        assert not backdrops[0].playing

    def test_the_wallpaper_in_sight_is_the_frame_being_shown(self, mock_gamepad, backdrops):
        desktop = _make_desktop(mock_gamepad, wallpaper=_SwitchableWallpaper())
        frame = QImage(desktop.size(), QImage.Format.Format_RGB32)
        frame.fill(QColor("#336699"))
        desktop._show_backdrop_frame(frame)
        in_sight = desktop.wallpaper_in_sight().toImage()
        assert in_sight.size() == desktop.size()
        assert in_sight.pixelColor(5, 5).name() == "#336699"

    def test_the_same_animation_in_new_colours_keeps_playing(self, mock_gamepad, monkeypatch):
        from domain.appearance.animation_tuning import Setting, Tuning
        from infrastructure.common.qt.ui.animated_backdrop import AnimatedBackdrop
        playing = MagicMock(spec=AnimatedBackdrop, animation=Animation.DRIFTING_LIGHTS)
        built = MagicMock(return_value=playing)
        monkeypatch.setattr("infrastructure.common.qt.desktop.desktop.animated_backdrop", built)
        wallpaper = _SwitchableWallpaper()
        desktop = _make_desktop(mock_gamepad, wallpaper=wallpaper)
        wallpaper.worn = replace(wallpaper.worn, tuning=Tuning().with_level(Setting.SPEED, 50))
        desktop.wear_wallpaper()
        playing.restyle.assert_called_once_with(wallpaper.worn)
        assert built.call_count == 1
        playing.close.assert_not_called()

    def test_another_animation_starts_afresh(self, mock_gamepad, backdrops):
        wallpaper = _SwitchableWallpaper()
        desktop = _make_desktop(mock_gamepad, wallpaper=wallpaper)
        wallpaper.worn = replace(wallpaper.worn, animation=Animation.NEBULA)
        desktop.wear_wallpaper()
        assert backdrops[0].closed
        assert len(backdrops) == 2

    def test_a_still_wallpaper_puts_the_animation_away(self, mock_gamepad, backdrops):
        wallpaper = _SwitchableWallpaper()
        desktop = _make_desktop(mock_gamepad, wallpaper=wallpaper)
        wallpaper.worn = None
        desktop.wear_wallpaper()
        assert backdrops[0].closed
        assert len(backdrops) == 1


class _CedingSurface(PlainSurface):
    """Stays mapped when ceded to an app, as the layer-shell and GNOME surfaces do."""

    def __init__(self):
        super().__init__()
        self._in_front = False

    def show_fullscreen(self):
        super().show_fullscreen()
        self._in_front = True

    def drop_below(self):
        self._in_front = False

    def is_visible(self):
        return self._in_front and super().is_visible()

    def is_on_screen(self):
        return super().is_visible()


class _FakeSoundPlayer(_FakeBackdrop):
    def __init__(self, *_args, **_kwargs):
        super().__init__()

    def hear(self, _sound):
        pass


class TestSceneryAroundACededApp:
    @pytest.fixture
    def sound(self, monkeypatch):
        made = []

        def build(*args, **kwargs):
            made.append(_FakeSoundPlayer())
            return made[-1]
        monkeypatch.setattr("infrastructure.common.qt.desktop.desktop.BackgroundSoundPlayer", build)
        return made

    def _ceded(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad, wallpaper=_SwitchableWallpaper(),
                                surface=_CedingSurface(), background_sound=MagicMock())
        desktop.show_fullscreen()
        desktop.hide_view()
        return desktop

    def test_a_ceded_desktop_is_still_until_the_app_reveals_it(self, mock_gamepad, backdrops, sound):
        self._ceded(mock_gamepad)
        assert not backdrops[0].playing

    def test_the_wallpaper_plays_around_the_apps_launcher(self, mock_gamepad, backdrops, sound):
        desktop = self._ceded(mock_gamepad)
        desktop.reveal_view(True)
        assert backdrops[0].playing

    def test_the_wallpaper_stops_once_the_app_covers_the_screen(self, mock_gamepad, backdrops, sound):
        desktop = self._ceded(mock_gamepad)
        desktop.reveal_view(True)
        desktop.reveal_view(False)
        assert not backdrops[0].playing

    def test_the_background_sound_leaves_the_app_alone(self, mock_gamepad, backdrops, sound):
        desktop = self._ceded(mock_gamepad)
        desktop.reveal_view(True)
        assert not sound[0].playing

    def test_a_withdrawn_desktop_stays_still_though_revealed(self, mock_gamepad, backdrops, sound):
        desktop = self._ceded(mock_gamepad)
        desktop.reveal_view(True)
        desktop.withdraw_view()
        assert not backdrops[0].playing


class _VideoWallpaper:
    def __init__(self, still):
        from domain.appearance.wallpaper import VideoWallpaper
        self.worn = VideoWallpaper("/home/user/city.mp4", still)

    def current(self):
        return self.worn


class TestVideoWallpaper:
    @pytest.fixture
    def videos(self, monkeypatch):
        made = []

        def build(_path, _show_frame, on_failure):
            video = _FakeBackdrop()
            video.fail = on_failure
            made.append(video)
            return video
        monkeypatch.setattr("infrastructure.common.qt.desktop.desktop.VideoLoop", build)
        return made

    def test_plays_only_while_the_desktop_is_in_front(self, mock_gamepad, videos):
        desktop = _make_desktop(mock_gamepad, wallpaper=_VideoWallpaper(None))
        assert not videos[0].playing
        desktop.show_fullscreen()
        assert videos[0].playing
        desktop.withdraw_view()
        assert not videos[0].playing

    def test_an_unplayable_video_gives_way_to_the_still_wallpaper(self, mock_gamepad, videos, tmp_path):
        from domain.shell.wallpaper import Wallpaper
        picture = QImage(64, 36, QImage.Format.Format_RGB32)
        picture.fill(QColor("#336699"))
        picture.save(str(tmp_path / "lake.png"))
        desktop = _make_desktop(
            mock_gamepad, wallpaper=_VideoWallpaper(Wallpaper(str(tmp_path / "lake.png"))))
        videos[0].fail()
        assert desktop.wallpaper_in_sight().toImage().pixelColor(5, 5).name() == "#336699"


class TestPause:
    def test_hides_the_desktop_and_lets_go_of_the_pad(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad)
        desktop.resume()
        assert mock_gamepad.top_handler() is not None

        desktop.pause()

        assert not desktop.snapshot().desktop_visible
        assert mock_gamepad.top_handler() is None


class TestWithdraw:
    def test_takes_the_home_chrome_down_with_the_desktop(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad)
        desktop.show_fullscreen()
        assert desktop.snapshot().hint_bar_mapped

        desktop.withdraw()

        shell = desktop.snapshot()
        assert not shell.desktop_visible
        assert not shell.hint_bar_mapped


class _RecordingApps(_FinishingApps):
    def __init__(self):
        super().__init__()
        self.launched = []

    def launch(self, app_id, command, args=(), env=None):
        self.launched.append(app_id)
        return True


class TestAppClosedWithoutAPad:
    @pytest.fixture
    def apps(self):
        return _RecordingApps()

    @pytest.fixture
    def desktop(self, mock_gamepad, apps):
        desktop = _make_desktop(
            mock_gamepad, apps=[App(name="Firefox", command="firefox", id="firefox")],
            process_manager=apps)
        desktop._wm.cached_windows.return_value = []
        desktop.show_desktop()
        mock_gamepad.inject("select")
        desktop.hide_view()
        return desktop

    def test_select_launches_the_closed_app_again(self, desktop, apps, mock_gamepad):
        assert not mock_gamepad.is_connected()
        apps.finish("firefox")

        mock_gamepad.inject("select")

        assert apps.launched == ["firefox", "firefox"]

    def test_the_desktop_stays_away_once_the_pad_was_unplugged(self, desktop, apps):
        desktop.withdraw()
        apps.finish("firefox")
        assert not desktop.snapshot().desktop_visible


def _first_tile_item(action):
    return MenuItem(label=action, action=action,
                    target=AppTarget(index=0, app_id="app0", name="App"))


class TestUnpinConfirmation:
    @pytest.fixture
    def pinning(self):
        return _FakePinning()

    @pytest.fixture
    def desktop(self, mock_gamepad, pinning):
        desktop = _make_desktop(mock_gamepad, pinning=pinning)
        desktop._tile_menu.dispatch(_first_tile_item(UNPIN))
        return desktop

    def test_asks_before_unpinning(self, desktop, pinning):
        assert desktop.snapshot().confirm.open
        assert pinning.unpinned == []

    def test_confirming_unpins_the_tile(self, desktop, pinning, mock_gamepad):
        mock_gamepad.inject("select")
        assert pinning.unpinned == [0]

    def test_declining_leaves_the_tile_pinned(self, desktop, pinning, mock_gamepad):
        mock_gamepad.inject("cancel")
        assert pinning.unpinned == []
        assert not desktop.snapshot().confirm.open


class TestAppFinished:
    @pytest.fixture
    def apps(self):
        return _FinishingApps()

    def test_brings_the_desktop_back_and_hands_it_the_pad(self, connected_gamepad, apps):
        desktop = _make_desktop(connected_gamepad, process_manager=apps)
        desktop.resume()
        desktop.hide_view()
        assert not desktop.snapshot().desktop_visible

        apps.finish("app0")

        assert desktop.snapshot().desktop_visible
        assert connected_gamepad.top_handler() is not None

    def test_stays_off_screen_without_a_controller(self, mock_gamepad, apps):
        desktop = _make_desktop(mock_gamepad, process_manager=apps)

        apps.finish("app0")

        assert not desktop.snapshot().desktop_visible
        assert mock_gamepad.top_handler() is not None


class TestTileSettings:
    @pytest.fixture
    def store(self):
        return _FakeTileSettingsStore()

    @pytest.fixture
    def desktop(self, mock_gamepad, store):
        desktop = _make_desktop(
            mock_gamepad, apps=[App(name="Netflix", command="vod", color="#e50914")],
            tile_settings=store)
        desktop.show()
        desktop._tile_menu.dispatch(_first_tile_item(SETTINGS))
        return desktop

    def test_a_picked_color_is_kept_and_painted_after_closing(
            self, desktop, store, mock_gamepad):
        for event in ("section_next", "section_next", "select", "select", "cancel"):
            mock_gamepad.inject(event)
        assert store.saved == [(0, {"X-Kasual-Color": TILE_COLORS[0]})]
        assert desktop.snapshot().tiles[0].color == TILE_COLORS[0].lower()

    def test_the_minimize_on_launch_choice_is_kept_after_closing(
            self, desktop, store, mock_gamepad):
        for event in ("section_next", "select", "cancel"):
            mock_gamepad.inject(event)
        assert store.saved == [(0, {"X-Kasual-MinimizeOnLaunch": "true"})]

    def test_a_picked_trigger_is_kept_after_closing(self, desktop, store, mock_gamepad):
        for event in ("select", "down", "down", "select", "cancel"):
            mock_gamepad.inject(event)
        assert store.saved == [(0, {"X-Kasual-RecallMenuTrigger": Trigger.HOME_HOLD})]

    def test_a_game_goes_by_its_librarys_shortcut(self, mock_gamepad):
        game = App(name="Witcher 3", command="steam", args=("steam://rungameid/292030",), id="w3")
        desktop = _make_desktop(mock_gamepad, apps=[game])
        assert desktop._apps.trigger_over(desktop._apps[0]) is GlobalTrigger.LEAVING_HOME

    def test_can_be_reopened_after_closing(self, desktop, mock_gamepad):
        mock_gamepad.inject("cancel")
        assert not desktop.snapshot().tile_settings.open
        desktop._tile_menu.dispatch(_first_tile_item(SETTINGS))
        assert desktop.snapshot().tile_settings.open


class TestReturningToTheSettingsAfterARestart:
    def test_opens_them_only_once_the_desktop_is_drawn(self, mock_gamepad, qtbot):
        desktop = _make_desktop(mock_gamepad)
        opened = []
        desktop.open_configuration_overlay = lambda return_to=None: opened.append(return_to)
        desktop.return_to_settings(SettingsPlace(2, 5))
        assert opened == []
        qtbot.waitUntil(lambda: opened == [SettingsPlace(2, 5)])


class TestPadReconnectedUnderTheConfiguration:
    def test_the_configuration_keeps_the_pad(self, mock_gamepad):
        desktop = _make_desktop(mock_gamepad)
        desktop.show_desktop()
        desktop.open_configuration_overlay()
        configuration_holds_it = mock_gamepad.top_handler()

        desktop.resume()

        assert mock_gamepad.top_handler() is configuration_holds_it


class TestQuestionOverTheConfiguration:
    @pytest.fixture
    def shown(self):
        return []

    @pytest.fixture
    def desktop(self, mock_gamepad, shown):
        desktop = _make_desktop(mock_gamepad)
        desktop.open_configuration_overlay()
        desktop._hintbar.show_hints = shown.append
        desktop.show_confirm("Restart?", lambda: None)
        return desktop

    def test_declining_brings_back_the_configurations_hints(
            self, desktop, shown, mock_gamepad):
        mock_gamepad.inject("cancel")
        assert shown[-1] is hints.CONFIGURATION_SECTIONS

    def test_hints_changed_under_the_question_wait_for_it_to_go(
            self, desktop, shown, mock_gamepad):
        desktop._dialogs.show_overlay_hints(hints.CONFIGURATION)
        assert hints.CONFIGURATION not in shown
        mock_gamepad.inject("cancel")
        assert shown[-1] is hints.CONFIGURATION


class TestOneTopBarOverlayAtATime:
    _OPENERS = ("open_notifications_overlay", "open_network_overlay", "open_configuration_overlay")

    @pytest.mark.parametrize("first", _OPENERS)
    @pytest.mark.parametrize("second", _OPENERS)
    def test_another_does_not_open_over_it(self, mock_gamepad, first, second):
        desktop = _make_desktop(mock_gamepad)
        getattr(desktop, first)()
        shown, holds_the_pad = desktop._dialogs.active_topbar_overlay, mock_gamepad.top_handler()
        getattr(desktop, second)()
        assert desktop._dialogs.active_topbar_overlay is shown
        assert mock_gamepad.top_handler() == holds_the_pad

    @pytest.mark.parametrize("opener", _OPENERS)
    @pytest.mark.parametrize("dismissed", [True, False])
    def test_it_opens_again_once_gone(self, mock_gamepad, opener, dismissed):
        desktop = _make_desktop(mock_gamepad)
        getattr(desktop, opener)()
        first = desktop._dialogs.active_topbar_overlay
        if dismissed:
            desktop.dismiss_overlays()
        else:
            mock_gamepad.inject("cancel")
        assert desktop._dialogs.active_topbar_overlay is None
        getattr(desktop, opener)()
        assert desktop._dialogs.active_topbar_overlay not in (None, first)


class _GrowingLibrary:
    launcher = "Steam"

    def __init__(self, *names):
        self.names = list(names)

    def shelf(self):
        from domain.provisioning.candidate import CandidateApp
        from domain.provisioning.game_library import GameShelf
        return GameShelf(self.launcher, [
            CandidateApp(key=name, app=App(name=name, command="x"), order=0, default_selected=False)
            for name in self.names])


class TestGamesInstalledWhileTheDesktopIsShown:
    @pytest.fixture
    def library(self):
        return _GrowingLibrary("Portal")

    @pytest.fixture
    def desktop(self, qtbot, mock_gamepad, library, monkeypatch):
        from domain.provisioning.add_apps import AppAdder
        from infrastructure.common.qt.desktop import library_watch
        monkeypatch.setattr(library_watch.LibraryWatch.__init__, "__defaults__", (10, None))
        desktop = _make_desktop(mock_gamepad, app_adder=AppAdder(None, MagicMock(), libraries=[library]))
        qtbot.addWidget(desktop)
        desktop.show_desktop()
        yield desktop
        desktop.withdraw_view()

    def test_a_new_game_gets_its_tile(self, qtbot, desktop, library):
        library.names.append("Doom")
        qtbot.waitUntil(lambda: desktop._shelves.size(0) == 2)

    def test_the_tiles_wait_until_an_open_overlay_closes(self, qtbot, desktop, library):
        overlay = MagicMock()
        desktop._overlays.register(overlay)
        library.names.append("Doom")
        qtbot.wait(100)
        assert desktop._shelves.size(0) == 1
        desktop._overlays.forget(overlay)
        qtbot.waitUntil(lambda: desktop._shelves.size(0) == 2)

    def test_a_desktop_out_of_sight_does_not_look_for_games(self, qtbot, desktop, library):
        desktop.withdraw_view()
        library.names.append("Doom")
        qtbot.wait(100)
        assert desktop._shelves.size(0) == 1
