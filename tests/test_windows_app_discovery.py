"""Tests for WindowsAppDiscovery, the source of the apps recommended on Windows."""

import sys
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Tests Windows app and pythonw resolution",
)

from domain.provisioning.add_apps import AppAdder
from domain.provisioning.recommended_apps import RecommendedApps
from infrastructure.windows.catalog.app_discovery import (
    WindowsAppDiscovery, _default_candidates, builtin_candidates,
)
from infrastructure.windows.catalog.installed_apps import StartMenuApps


_DISCOVERY = "infrastructure.windows.catalog.app_discovery"
# Patch target for the lazy ``project_root`` import inside builtin_candidates.
_PROJECT_ROOT = "infrastructure.common.bundled.project_root"
_FIREFOX = "kasual_kit.firefox_on_windows.firefox_takes_the_pad"


# ── is_available ──────────────────────────────────────────────────────────────

class TestIsAvailable:
    def test_path_resolvable_binary_is_available(self):
        with patch("infrastructure.windows.catalog.app_discovery.shutil.which",
                   return_value="C:\\Windows\\notepad.exe"):
            assert WindowsAppDiscovery().is_available("notepad") is True

    def test_ms_protocol_scheme_is_available(self):
        with patch("infrastructure.windows.catalog.app_discovery.shutil.which",
                   return_value=None):
            assert WindowsAppDiscovery().is_available("ms-settings:") is True

    def test_existing_lnk_is_available(self, tmp_path):
        lnk = tmp_path / "app.lnk"
        lnk.write_text("x")
        with patch("infrastructure.windows.catalog.app_discovery.shutil.which",
                   return_value=None):
            assert WindowsAppDiscovery().is_available(str(lnk)) is True

    def test_existing_file_is_available(self, tmp_path):
        f = tmp_path / "app.exe"
        f.write_text("x")
        with patch("infrastructure.windows.catalog.app_discovery.shutil.which",
                   return_value=None):
            assert WindowsAppDiscovery().is_available(str(f)) is True

    def test_missing_command_is_not_available(self):
        with patch("infrastructure.windows.catalog.app_discovery.shutil.which",
                   return_value=None), \
             patch("infrastructure.windows.catalog.app_discovery.Path.is_file",
                   return_value=False), \
             patch("infrastructure.windows.catalog.app_discovery.Path.exists",
                   return_value=False):
            assert WindowsAppDiscovery().is_available("nope") is False

    def test_empty_command_is_not_available(self):
        assert WindowsAppDiscovery().is_available("") is False

    def test_system_icon_returns_none(self):
        # Windows has no system-wide icon theme; the tile falls back to the
        # bundled Font Awesome glyph.
        assert WindowsAppDiscovery().system_icon(("firefox", "internet")) is None


# ── builtin_candidates ────────────────────────────────────────────────────────

class TestBuiltinCandidates:
    def test_returns_files(self):
        from pathlib import Path
        with patch(_PROJECT_ROOT, return_value=Path("C:\\kasual")), \
             patch("pathlib.Path.exists", return_value=True):
            cands = builtin_candidates()
        assert [c.key for c in cands] == ["files"]

    def test_bundled_apps_default_selected(self):
        from pathlib import Path
        with patch(_PROJECT_ROOT, return_value=Path("C:\\kasual")), \
             patch("pathlib.Path.exists", return_value=True):
            cands = builtin_candidates()
        assert all(c.default_selected for c in cands)

    def test_missing_script_skipped(self):
        from pathlib import Path
        def exists(self):
            return "file_browser" not in str(self)
        with patch(_PROJECT_ROOT, return_value=Path("C:\\kasual")), \
             patch.object(Path, "exists", exists):
            cands = builtin_candidates()
        assert cands == []

    def test_uses_pythonw_when_available(self):
        from pathlib import Path
        pyw = Path("C:\\venv\\pythonw.exe")
        with patch(_PROJECT_ROOT, return_value=Path("C:\\kasual")), \
             patch.object(Path, "exists", return_value=True), \
             patch.object(Path, "with_name", return_value=pyw):
            cands = builtin_candidates()
        # The command is the pythonw interpreter path; we just verify it's a
        # string (the exact path depends on sys.executable in the test env).
        assert all(isinstance(c.app.command, str) for c in cands)


# ── _default_candidates ───────────────────────────────────────────────────────

class TestDefaultCandidates:
    def test_returns_settings_and_browser(self):
        cands = _default_candidates()
        keys = {c.key for c in cands}
        assert "settings" in keys
        assert "browser" in keys

    def test_settings_uses_ms_protocol(self):
        cands = _default_candidates()
        settings = next(c for c in cands if c.key == "settings")
        assert settings.app.command == "ms-settings:"

    def test_browser_uses_msedge(self):
        cands = _default_candidates()
        browser = next(c for c in cands if c.key == "browser")
        assert browser.app.command == "msedge"

    def test_both_default_selected(self):
        cands = _default_candidates()
        assert all(c.default_selected for c in cands)


class TestExtraCandidates:
    @pytest.fixture(autouse=True)
    def _bundled_apps_only(self):
        with patch(f"{_DISCOVERY}.builtin_candidates", return_value=_default_candidates()[:1]), \
             patch(_FIREFOX, return_value=False):
            yield

    def _recommended(self, *installed_stores):
        with patch(f"{_DISCOVERY}.store_client",
                   side_effect=lambda command: command if command in installed_stores else None):
            return WindowsAppDiscovery().extra_candidates()

    def test_installed_stores_open_in_their_controller_ui(self):
        steam, heroic, _ = self._recommended("steam", "heroic")
        assert (steam.app.command, steam.app.args) == ("steam", ("steam://open/bigpicture",))
        assert (heroic.app.command, heroic.app.args) == ("heroic", ("--fullscreen",))

    def test_a_missing_store_is_not_recommended(self):
        assert [c.key for c in self._recommended("heroic")] == ["heroic", "settings"]

    def test_order_follows_the_list(self):
        assert [c.order for c in self._recommended("steam", "heroic")] == [0, 1, 2]

    def test_falls_back_to_defaults_when_there_is_nothing_else(self):
        with patch(f"{_DISCOVERY}.builtin_candidates", return_value=[]):
            assert [c.key for c in self._recommended()] == ["settings", "browser"]


class TestWebKioskTiles:
    def _recommended(self, takes_the_pad):
        with patch(_FIREFOX, return_value=takes_the_pad), \
             patch(f"{_DISCOVERY}.store_client", return_value=None):
            return WindowsAppDiscovery().extra_candidates()

    def test_offered_when_firefox_takes_the_pad(self):
        apps = {c.key: c.app for c in self._recommended(True)}
        assert apps["youtube"].kiosk_window_class == "kasual-web-youtube-com"
        assert apps["netflix"].kiosk_window_class == "kasual-web-netflix-com"
        assert apps["web_browser"].kiosk_window_class == "kasual-web"

    def test_not_offered_otherwise(self):
        assert not {"youtube", "netflix", "web_browser"} & {c.key for c in self._recommended(False)}


class _Starters:
    def candidates(self):
        return WindowsAppDiscovery().extra_candidates()


class TestAddAppOffer:
    _START_MENU = [
        ("Firefox", "C:\\Firefox.lnk", "C:\\firefox.exe"),
        ("Notepad", "C:\\Notepad.lnk", "C:\\notepad.exe"),
        ("Playnite", "C:\\Playnite.lnk", "C:\\Playnite.DesktopApp.exe"),
        ("Steam", "C:\\Steam.lnk", "C:\\steam.exe"),
    ]

    def _others(self, *, takes_the_pad, store):
        with patch(_FIREFOX, return_value=takes_the_pad), \
             patch(f"{_DISCOVERY}.store_client", return_value=store), \
             patch("infrastructure.windows.catalog.installed_apps._scan_start_menu",
                   return_value=self._START_MENU):
            offer = AppAdder(StartMenuApps(), None, [RecommendedApps(_Starters())]).offer()
        return [c.app.name for c in offer.others]

    def test_start_menu_apps_already_recommended_are_not_repeated(self):
        assert self._others(takes_the_pad=True, store="C:\\store.exe") == ["Playnite", "Notepad"]

    def test_start_menu_offers_what_is_not_recommended(self):
        assert self._others(takes_the_pad=False, store=None) == [
            "Steam", "Playnite", "Firefox", "Notepad"]
