"""Tests for what each compositor's backend hands the composition root."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from infrastructure.cinnamon.display.wallpaper import CinnamonSystemWallpaper
from infrastructure.cinnamon.wm.window_manager import CinnamonWindowManager
from infrastructure.common.qt.ui.glass import NoBackdrop
from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard
from infrastructure.common.qt.ui.screen_placement import (
    RelaunchingPlacement, RemappingPlacement, RepositioningPlacement,
)
from infrastructure.cosmic.display.wallpaper import CosmicSystemWallpaper
from infrastructure.cosmic.wm.window_manager import CosmicWindowManager
from infrastructure.gnome.display.primary import GnomePrimaryDisplay
from infrastructure.gnome.display.wallpaper import GnomeSystemWallpaper
from infrastructure.gnome.qt.glass import GnomeBackdrop
from infrastructure.gnome.qt.overlay_surfaces import GnomeOverlays
from infrastructure.gnome.qt.placement import GnomePlacement
from infrastructure.gnome.qt.surface import GnomeSurface
from infrastructure.gnome.wm.window_manager import GnomeWindowManager
from infrastructure.kde.display.wallpaper import KdeSystemWallpaper
from infrastructure.kde.wm.window_manager import KWinWindowManager
from infrastructure.linux import backend as linux_backend
from infrastructure.linux.backend import NullWindowManager, backend_for
from infrastructure.linux.compositor import Compositor
from infrastructure.linux.display import blur_behind
from infrastructure.linux.display.wallpaper import PcmanfmWallpaper
from infrastructure.linux.wayland.client import WaylandError
from infrastructure.linux.wayland.overlay_surfaces import LayerShellOverlays, OrdinaryOverlays
from infrastructure.linux.wayland.surface import LayerShellSurface
from infrastructure.wlroots.display.wallpaper import (
    HyprlandWallpaper, SwayWallpaper, WayfireWallpaper,
)
from infrastructure.wlroots.wm.hyprland import HyprlandWindowManager
from infrastructure.wlroots.wm.sway import SwayWindowManager

_FOREIGN_TOPLEVEL = "infrastructure.wlroots.wm.foreign_toplevel.build"
_GNOME_HELPER = "infrastructure.gnome.helper.helper_present"
_CINNAMON_HELPER = "infrastructure.cinnamon.extension.ensure_helper_running"
_COSMIC_WM = "infrastructure.cosmic.wm.window_manager"
_LAYER_SHELL = "infrastructure.linux.wayland.layer_shell.is_available"

_WLROOTS = [Compositor.SWAY, Compositor.HYPRLAND, Compositor.LABWC, Compositor.WAYFIRE]


@pytest.fixture
def wayland(qapp):
    with patch.object(linux_backend.QGuiApplication, "platformName", return_value="wayland"), \
         patch(_LAYER_SHELL, return_value=True):
        yield


class TestWindowManager:
    @pytest.mark.parametrize("compositor, adapter", [
        (Compositor.SWAY, SwayWindowManager), (Compositor.HYPRLAND, HyprlandWindowManager)])
    def test_wlroots_compositors_with_a_cli_have_their_own(self, qapp, compositor, adapter):
        assert isinstance(backend_for(compositor).window_manager(), adapter)

    def test_kwin(self, qapp):
        with patch("infrastructure.kde.wm.window_manager.KWinScripts"):
            assert isinstance(backend_for(Compositor.KDE).window_manager(), KWinWindowManager)

    @pytest.mark.parametrize(
        "compositor", [Compositor.LABWC, Compositor.WAYFIRE, Compositor.UNKNOWN])
    def test_the_rest_share_the_toplevel_protocol(self, compositor):
        with patch(_FOREIGN_TOPLEVEL) as build:
            assert backend_for(compositor).window_manager() is build.return_value

    def test_without_the_toplevel_protocol_there_is_none(self):
        with patch(_FOREIGN_TOPLEVEL, return_value=None):
            assert isinstance(backend_for(Compositor.UNKNOWN).window_manager(), NullWindowManager)

    @pytest.mark.parametrize("present, adapter", [
        (True, GnomeWindowManager), (False, NullWindowManager)])
    def test_gnome_needs_its_helper(self, qapp, present, adapter):
        with patch(_GNOME_HELPER, return_value=present):
            assert isinstance(backend_for(Compositor.GNOME).window_manager(), adapter)

    @pytest.mark.parametrize("runs, adapter", [
        (True, CinnamonWindowManager), (False, NullWindowManager)])
    def test_cinnamon_needs_its_helper(self, qapp, runs, adapter):
        with patch(_CINNAMON_HELPER, return_value=runs):
            assert isinstance(backend_for(Compositor.CINNAMON).window_manager(), adapter)

    def test_cosmic(self, qapp):
        with patch(f"{_COSMIC_WM}.CosmicToplevels"), patch(f"{_COSMIC_WM}.WaylandClient"):
            assert isinstance(backend_for(Compositor.COSMIC).window_manager(), CosmicWindowManager)

    @pytest.mark.parametrize(
        "refusal", [WaylandError("no toplevel management"), OSError("no such socket")])
    def test_cosmic_without_its_protocols_has_none(self, qapp, refusal):
        with patch(f"{_COSMIC_WM}.CosmicToplevels", side_effect=refusal), \
             patch(f"{_COSMIC_WM}.WaylandClient"):
            assert isinstance(backend_for(Compositor.COSMIC).window_manager(), NullWindowManager)


class TestSystemWallpaper:
    @pytest.mark.parametrize("compositor, adapter", [
        (Compositor.KDE, KdeSystemWallpaper), (Compositor.GNOME, GnomeSystemWallpaper),
        (Compositor.CINNAMON, CinnamonSystemWallpaper), (Compositor.COSMIC, CosmicSystemWallpaper),
        (Compositor.SWAY, SwayWallpaper), (Compositor.HYPRLAND, HyprlandWallpaper),
        (Compositor.WAYFIRE, WayfireWallpaper), (Compositor.LABWC, PcmanfmWallpaper),
        (Compositor.UNKNOWN, PcmanfmWallpaper)])
    def test_each_desktop_is_asked_its_own_way(self, compositor, adapter):
        assert type(backend_for(compositor).system_wallpaper()) is adapter

    def test_with_neither_pcmanfm_nor_a_static_file_there_is_none(self, monkeypatch, tmp_path):
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
        monkeypatch.setenv("XDG_CONFIG_DIRS", str(tmp_path / "etc"))
        assert backend_for(Compositor.UNKNOWN).system_wallpaper().current() is None


class TestDesktopSurface:
    def _built_with(self, compositor):
        with patch.object(linux_backend, "LayerShellSurface") as surface:
            backend_for(compositor).desktop_surface()
        return surface.call_args.kwargs

    @pytest.mark.parametrize("present, surface", [(True, GnomeSurface), (False, LayerShellSurface)])
    def test_gnome_asks_for_its_helper_every_time(self, present, surface):
        backend = backend_for(Compositor.GNOME)
        with patch(_GNOME_HELPER, return_value=not present):
            backend.desktop_surface()
        with patch(_GNOME_HELPER, return_value=present):
            assert isinstance(backend.desktop_surface(), surface)

    @pytest.mark.parametrize("compositor, keyboard", [
        (Compositor.KDE, Keyboard.ON_DEMAND), (Compositor.HYPRLAND, Keyboard.ON_DEMAND),
        (Compositor.WAYFIRE, Keyboard.ON_DEMAND), (Compositor.UNKNOWN, Keyboard.ON_DEMAND),
        (Compositor.COSMIC, Keyboard.EXCLUSIVE), (Compositor.SWAY, Keyboard.EXCLUSIVE),
        (Compositor.LABWC, Keyboard.EXCLUSIVE), (Compositor.CINNAMON, Keyboard.EXCLUSIVE)])
    def test_the_keyboard_is_asked_for_the_way_the_compositor_grants_it(
            self, qapp, compositor, keyboard):
        assert self._built_with(compositor)["keyboard_in_front"] == keyboard

    @pytest.mark.parametrize("compositor, sinks", [
        *((compositor, True) for compositor in _WLROOTS), (Compositor.COSMIC, True),
        (Compositor.KDE, False), (Compositor.CINNAMON, False), (Compositor.UNKNOWN, False)])
    def test_it_cedes_by_sinking_where_staying_on_top_would_cover_the_app(
            self, qapp, compositor, sinks):
        assert self._built_with(compositor)["cede_to_bottom"] is sinks

    @pytest.mark.parametrize("compositor, recovers", [
        (Compositor.COSMIC, True), (Compositor.SWAY, False), (Compositor.KDE, False)])
    def test_only_cosmic_has_to_win_the_keyboard_back(self, qapp, compositor, recovers):
        recovery = self._built_with(compositor)["keyboard_recovery"]
        assert (type(recovery).__name__ == "CosmicKeyboardRecovery") is recovers


class TestOverlaySurfaces:
    @pytest.mark.parametrize("compositor", [Compositor.KDE, Compositor.COSMIC, Compositor.UNKNOWN])
    def test_layer_shell_sizes_the_overlays_and_keeps_their_alpha(self, wayland, compositor):
        surfaces = backend_for(compositor).overlay_surfaces()
        assert isinstance(surfaces, LayerShellOverlays)
        assert surfaces.sized_by_compositor and not surfaces.fullscreen_loses_translucency

    @pytest.mark.parametrize("compositor, parked", [
        (Compositor.COSMIC, True), (Compositor.CINNAMON, True),
        (Compositor.KDE, False), (Compositor.SWAY, False), (Compositor.HYPRLAND, False)])
    def test_where_a_layer_surface_cannot_come_back_it_never_leaves(
            self, wayland, compositor, parked):
        parking = backend_for(compositor).overlay_surfaces().parking(MagicMock(), Anchor.ALL)
        assert (parking is not None) is parked

    @pytest.mark.parametrize("compositor, adapter", [
        (Compositor.COSMIC, OrdinaryOverlays), (Compositor.GNOME, GnomeOverlays)])
    def test_without_layer_shell_an_overlay_sizes_itself(self, wayland, compositor, adapter):
        with patch(_LAYER_SHELL, return_value=False):
            surfaces = backend_for(compositor).overlay_surfaces()
        assert type(surfaces) is adapter
        assert not surfaces.sized_by_compositor
        assert surfaces.fullscreen_loses_translucency and surfaces.unmap_waits_for_frame_callback

    def test_gnome_never_uses_an_installed_layer_shell(self, wayland):
        assert isinstance(backend_for(Compositor.GNOME).overlay_surfaces(), GnomeOverlays)

    @pytest.mark.parametrize("compositor", [Compositor.KDE, Compositor.GNOME])
    def test_off_wayland_they_are_plain_windows(self, qapp, compositor):
        surfaces = backend_for(compositor).overlay_surfaces()
        assert not (surfaces.sized_by_compositor or surfaces.fullscreen_loses_translucency
                    or surfaces.unmap_waits_for_frame_callback)


class TestDisplayPlacement:
    @pytest.mark.parametrize("compositor, placement", [
        (Compositor.KDE, RemappingPlacement), (Compositor.SWAY, RemappingPlacement),
        (Compositor.COSMIC, RelaunchingPlacement), (Compositor.CINNAMON, RelaunchingPlacement),
        (Compositor.GNOME, GnomePlacement)])
    def test_on_wayland(self, wayland, compositor, placement):
        assert type(backend_for(compositor).display_placement(MagicMock())) is placement

    def test_without_layer_shell_windows_are_repositioned(self, wayland):
        with patch(_LAYER_SHELL, return_value=False):
            placement = backend_for(Compositor.COSMIC).display_placement(MagicMock())
        assert isinstance(placement, RepositioningPlacement)


@pytest.mark.parametrize("compositor, present, lent", [
    (Compositor.GNOME, True, True), (Compositor.GNOME, False, False), (Compositor.KDE, True, False)])
def test_only_gnome_with_its_helper_lends_the_primary_display(compositor, present, lent):
    with patch(_GNOME_HELPER, return_value=present):
        primary = backend_for(compositor).primary_display()
    assert isinstance(primary, GnomePrimaryDisplay) is lent


class TestBackdrop:
    @pytest.mark.parametrize("compositor", [Compositor.KDE, Compositor.COSMIC])
    def test_ext_background_effect_compositors_blur_behind(self, compositor):
        blur = blur_behind.BlurBehindBackdrop(MagicMock())
        with patch.object(blur_behind, "blur_behind_backdrop", return_value=blur):
            assert backend_for(compositor).backdrop(MagicMock()) is blur

    @pytest.mark.parametrize("compositor", [Compositor.KDE, Compositor.COSMIC])
    def test_without_kwindowsystem_there_is_no_blur_to_pretend(self, compositor):
        with patch.object(blur_behind, "blur_behind_backdrop", return_value=None):
            assert isinstance(backend_for(compositor).backdrop(MagicMock()), NoBackdrop)

    @pytest.mark.parametrize("present, backdrop", [(True, GnomeBackdrop), (False, NoBackdrop)])
    def test_gnome_frosts_through_its_helper(self, present, backdrop):
        from infrastructure.common.qt.ui.theme import theme_named
        glass = theme_named("glass", None).glass
        with patch(_GNOME_HELPER, return_value=present):
            assert isinstance(backend_for(Compositor.GNOME).backdrop(glass), backdrop)

    def test_kwindowsystem_without_its_wayland_plugin_blurs_nothing(self, tmp_path):
        with patch.object(blur_behind.QCoreApplication, "libraryPaths",
                          return_value=[str(tmp_path)]):
            assert blur_behind.blur_behind_backdrop() is None

    def test_kwindowsystem_with_its_wayland_plugin_blurs(self, tmp_path):
        plugin = tmp_path / blur_behind._WAYLAND_PLUGIN
        plugin.parent.mkdir(parents=True)
        plugin.touch()
        with patch.object(blur_behind.QCoreApplication, "libraryPaths",
                          return_value=[str(tmp_path)]), \
             patch.object(blur_behind, "_bind_blur_behind", return_value=MagicMock()):
            assert isinstance(blur_behind.blur_behind_backdrop(), blur_behind.BlurBehindBackdrop)


@pytest.mark.parametrize("compositor", list(Compositor))
def test_the_restart_curtain_gets_a_backend_without_the_desktop_widgets(compositor):
    root = Path(__file__).parent.parent
    loaded = subprocess.run(
        [sys.executable, "-c",
         "import sys\n"
         "from infrastructure.linux.backend import backend_for\n"
         "from infrastructure.linux.compositor import Compositor\n"
         f"backend_for(Compositor({compositor.value!r}))\n"
         "print(*sys.modules)"],
        cwd=root / "src", env={**os.environ, "PYTHONPATH": str(root / "lib")},
        capture_output=True, text=True, check=True).stdout.split()
    assert not {"qtawesome", "infrastructure.common.qt.desktop"} & set(loaded)


class TestNullWindowManager:
    def test_empty_window_list(self):
        assert NullWindowManager().cached_windows() == []

    def test_operations_are_noops(self):
        wm = NullWindowManager()
        wm.start_periodic_refresh()
        wm.activate_window("w")
        wm.minimize_windows_for_pids({1, 2})
        wm.close()

    def test_on_windows_updated_returns_unsubscribe(self):
        unsub = NullWindowManager().on_windows_updated(lambda _: None)
        unsub()
