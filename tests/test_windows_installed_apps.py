import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Tests the Windows Start Menu scan")

from domain.input.vocabulary import GlobalTrigger
from infrastructure.windows.catalog.installed_apps import StartMenuApps, _depth, _slug


def _rows(*triples):
    """Build a list of (name, lnk, target) tuples for _scan_start_menu mock."""
    return list(triples)


def _patch_scan(rows):
    return patch("infrastructure.windows.catalog.installed_apps._scan_start_menu",
                 return_value=rows)


class TestStartMenuAppsCuration:
    def test_skip_name_filters_uninstallers(self):
        rows = _rows(
            ("Firefox", "C:\\Programs\\Mozilla Firefox.lnk", "C:\\ff.exe"),
            ("Uninstall Firefox", "C:\\Programs\\Uninstall.lnk", "C:\\un.exe"),
        )
        with _patch_scan(rows):
            cands = StartMenuApps().scan()
        names = [c.app.name for c in cands]
        assert "Firefox" in names
        assert "Uninstall Firefox" not in names

    def test_skip_name_filters_help_and_docs(self):
        rows = _rows(
            ("Read Me", "C:\\x.lnk", "C:\\read.exe"),
            ("Help", "C:\\x.lnk", "C:\\help.exe"),
            ("Documentation", "C:\\x.lnk", "C:\\docs.exe"),
            ("Website", "C:\\x.lnk", "C:\\web.exe"),
            ("License", "C:\\x.lnk", "C:\\lic.exe"),
            ("App", "C:\\app.lnk", "C:\\app.exe"),
        )
        with _patch_scan(rows):
            names = [c.app.name for c in StartMenuApps().scan()]
        assert names == ["App"]

    @pytest.mark.parametrize("name", [
        "Usuń grę Fable", "Odinstaluj program", "Podręczniki firmy EPSON", "SharpKeys FAQ"])
    def test_polish_uninstallers_and_manuals_are_skipped(self, name):
        with _patch_scan(_rows((name, "C:\\x.lnk", "C:\\x.exe"))):
            assert StartMenuApps().scan() == []

    def test_skip_target_filters_installers(self):
        rows = _rows(
            ("App", "C:\\app.lnk", "C:\\app.exe"),
            ("Setup", "C:\\setup.lnk", "C:\\setup.exe"),
            ("Update", "C:\\up.lnk", "C:\\updater.exe"),
            ("MSI", "C:\\msi.lnk", "C:\\msiexec.exe"),
        )
        with _patch_scan(rows):
            names = [c.app.name for c in StartMenuApps().scan()]
        assert names == ["App"]

    def test_skip_folder_filters_system_tools(self):
        rows = _rows(
            ("App", "C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\app.lnk",
             "C:\\app.exe"),
            ("Admin Tool",
             "C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\Administrative Tools\\admin.lnk",
             "C:\\admin.exe"),
            ("Sys Tool",
             "C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\Windows System\\sys.lnk",
             "C:\\sys.exe"),
        )
        with _patch_scan(rows):
            names = [c.app.name for c in StartMenuApps().scan()]
        assert names == ["App"]

    def test_kasual_desktop_does_not_offer_itself(self):
        rows = _rows(
            ("Kasual Desktop", "C:\\Programs\\Kasual Desktop.lnk",
             str(Path(sys.executable).with_name("pythonw.exe"))),
            ("Another Python app", "C:\\Programs\\other.lnk", "C:\\Python\\pythonw.exe"),
        )
        with _patch_scan(rows):
            names = [c.app.name for c in StartMenuApps().scan()]
        assert names == ["Another Python app"]

    def test_non_exe_target_skipped(self):
        rows = _rows(
            ("App", "C:\\app.lnk", "C:\\app.exe"),
            ("Doc", "C:\\doc.lnk", "C:\\readme.pdf"),
        )
        with _patch_scan(rows):
            names = [c.app.name for c in StartMenuApps().scan()]
        assert names == ["App"]

    def test_empty_scan_returns_empty(self):
        with _patch_scan([]):
            assert StartMenuApps().scan() == []


class TestStartMenuAppsDedupe:
    def test_dedupes_by_target_basename(self):
        # Two shortcuts pointing at the same exe → one candidate.
        rows = _rows(
            ("Firefox", "C:\\Programs\\Firefox.lnk", "C:\\ff.exe"),
            ("Mozilla Firefox",
             "C:\\Programs\\Mozilla\\Firefox.lnk", "C:\\ff.exe"),
        )
        with _patch_scan(rows):
            cands = StartMenuApps().scan()
        assert len(cands) == 1

    def test_keeps_shallowest_shortcut(self):
        # When two shortcuts share a target, the one with the smallest depth
        # (most prominent) is kept.
        rows = _rows(
            ("Deep", "C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\Folder\\Sub\\deep.lnk",
             "C:\\app.exe"),
            ("Top", "C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\top.lnk",
             "C:\\app.exe"),
        )
        with _patch_scan(rows):
            cands = StartMenuApps().scan()
        assert len(cands) == 1
        assert cands[0].app.name == "Top"


class TestStartMenuAppsCandidates:
    def _scan(self, *rows):
        with _patch_scan(_rows(*rows)):
            return StartMenuApps().scan()

    def test_sorted_by_name_and_never_pre_selected(self):
        found = self._scan(("Zebra", "C:\\z.lnk", "C:\\z.exe"),
                           ("Steam", "C:\\steam.lnk", "C:\\steam.exe"),
                           ("apple", "C:\\a.lnk", "C:\\a.exe"))
        assert [c.app.name for c in found] == ["apple", "Steam", "Zebra"]
        assert not any(c.default_selected for c in found)

    def test_launches_the_shortcut_and_matches_the_program(self):
        app = self._scan(("App", "C:\\Programs\\app.lnk", "C:\\MyApp.exe"))[0].app
        assert (app.command, app.wm_class) == ("C:\\Programs\\app.lnk", "myapp")

    def test_only_steam_leaves_home_to_the_app(self):
        notepad, steam = self._scan(("Steam", "C:\\steam.lnk", "C:\\steam.exe"),
                                    ("Notepad", "C:\\np.lnk", "C:\\notepad.exe"))
        assert steam.app.recall_menu_trigger == GlobalTrigger.LEAVING_HOME
        assert notepad.app.recall_menu_trigger == GlobalTrigger.NOT_CHOSEN


# ── _slug ─────────────────────────────────────────────────────────────────────

class TestSlug:
    def test_lowercases(self):
        assert _slug("Firefox") == "firefox"

    def test_replaces_non_alnum_with_dash(self):
        assert _slug("My App") == "my-app"

    def test_strips_leading_and_trailing_dashes(self):
        assert _slug("--weird--") == "weird"

    def test_keeps_dots_and_dashes(self):
        assert _slug("org.kde.konsole") == "org.kde.konsole"

    def test_empty_string_returns_empty(self):
        assert _slug("") == ""


# ── _depth ────────────────────────────────────────────────────────────────────

class TestDepth:
    def test_top_level_is_zero(self):
        lnk = "C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\app.lnk"
        assert _depth(lnk) == 0

    def test_one_folder_deep_is_one(self):
        lnk = "C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\Folder\\app.lnk"
        assert _depth(lnk) == 1

    def test_two_folders_deep_is_two(self):
        lnk = "C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\A\\B\\app.lnk"
        assert _depth(lnk) == 2

    def test_no_programs_returns_large(self):
        # A path without a 'Programs' segment → 99 (sorts last).
        lnk = "C:\\Shortcuts\\app.lnk"
        assert _depth(lnk) == 99

    def test_case_insensitive_programs(self):
        lnk = "C:\\programdata\\microsoft\\windows\\start menu\\programs\\app.lnk"
        assert _depth(lnk) == 0


# ── _scan_start_menu ──────────────────────────────────────────────────────────

class TestScanStartMenu:
    def _proc(self, stdout=b"", returncode=0):
        proc = MagicMock()
        proc.stdout = stdout
        proc.returncode = returncode
        return proc

    def test_parses_name_tab_lnk_tab_target(self):
        out = "Firefox\tC:\\ff.lnk\tC:\\ff.exe\n".encode("utf-8")
        with patch("infrastructure.windows.catalog.installed_apps.subprocess.run",
                   return_value=self._proc(out)):
            from infrastructure.windows.catalog.installed_apps import _scan_start_menu
            rows = _scan_start_menu()
        assert rows == [("Firefox", "C:\\ff.lnk", "C:\\ff.exe")]

    def test_parses_multiple_lines(self):
        out = ("A\tC:\\a.lnk\tC:\\a.exe\n"
               "B\tC:\\b.lnk\tC:\\b.exe\n").encode("utf-8")
        with patch("infrastructure.windows.catalog.installed_apps.subprocess.run",
                   return_value=self._proc(out)):
            from infrastructure.windows.catalog.installed_apps import _scan_start_menu
            rows = _scan_start_menu()
        assert len(rows) == 2

    def test_skips_lines_without_three_fields(self):
        out = ("A\tC:\\a.lnk\tC:\\a.exe\n"
               "BadLine\n"
               "B\tC:\\b.lnk\tC:\\b.exe\n").encode("utf-8")
        with patch("infrastructure.windows.catalog.installed_apps.subprocess.run",
                   return_value=self._proc(out)):
            from infrastructure.windows.catalog.installed_apps import _scan_start_menu
            rows = _scan_start_menu()
        assert len(rows) == 2

    def test_skips_lines_with_empty_name(self):
        out = ("\tC:\\a.lnk\tC:\\a.exe\n"
               "B\tC:\\b.lnk\tC:\\b.exe\n").encode("utf-8")
        with patch("infrastructure.windows.catalog.installed_apps.subprocess.run",
                   return_value=self._proc(out)):
            from infrastructure.windows.catalog.installed_apps import _scan_start_menu
            rows = _scan_start_menu()
        assert len(rows) == 1
        assert rows[0][0] == "B"

    def test_strips_whitespace_from_fields(self):
        out = "  Firefox  \t C:\\ff.lnk \t C:\\ff.exe \n".encode("utf-8")
        with patch("infrastructure.windows.catalog.installed_apps.subprocess.run",
                   return_value=self._proc(out)):
            from infrastructure.windows.catalog.installed_apps import _scan_start_menu
            rows = _scan_start_menu()
        assert rows == [("Firefox", "C:\\ff.lnk", "C:\\ff.exe")]

    def test_exception_returns_empty(self):
        with patch("infrastructure.windows.catalog.installed_apps.subprocess.run",
                   side_effect=TimeoutError):
            from infrastructure.windows.catalog.installed_apps import _scan_start_menu
            assert _scan_start_menu() == []
