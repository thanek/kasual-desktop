import pytest

from infrastructure.windows.input import steam_menu
from infrastructure.windows.input.steam_menu import SteamMenu

ANSWERED = "[2026-12-27 16:45:26] Guide button sent to JS\n"
IGNORED = "[2026-12-27 16:45:28] Guide button skipped due to length\n"


@pytest.fixture
def log(tmp_path, monkeypatch):
    (tmp_path / "logs").mkdir()
    log = tmp_path / "logs" / "controller_ui.txt"
    log.write_text(ANSWERED)
    monkeypatch.setattr(steam_menu.steam, "steam_dir", lambda: tmp_path)
    return log


@pytest.fixture
def escapes(monkeypatch):
    pressed = []
    monkeypatch.setattr(steam_menu, "_press_escape", lambda: pressed.append(True))
    return pressed


def _append(log, entry):
    with open(log, "a") as entries:
        entries.write(entry)


def test_a_menu_opened_by_this_press_is_closed(log, escapes):
    menu = SteamMenu()
    menu.guide_went_down()
    _append(log, ANSWERED)
    menu.close_if_guide_opened_it()
    assert escapes == [True]


@pytest.mark.parametrize("entry", ["", IGNORED])
def test_no_key_is_pressed_when_steam_kept_out(log, escapes, entry):
    menu = SteamMenu()
    menu.guide_went_down()
    _append(log, entry)
    menu.close_if_guide_opened_it()
    assert escapes == []


def test_an_answer_to_a_forgotten_press_is_left_alone(log, escapes):
    menu = SteamMenu()
    menu.guide_went_down()
    menu.forget_guide()
    _append(log, ANSWERED)
    menu.close_if_guide_opened_it()
    assert escapes == []


def test_a_log_steam_started_anew_is_read_from_its_beginning(log, escapes):
    _append(log, IGNORED * 3)
    menu = SteamMenu()
    menu.guide_went_down()
    log.write_text(ANSWERED)
    menu.close_if_guide_opened_it()
    assert escapes == [True]


def test_without_steam_nothing_happens(monkeypatch, escapes):
    monkeypatch.setattr(steam_menu.steam, "steam_dir", lambda: None)
    menu = SteamMenu()
    menu.guide_went_down()
    menu.close_if_guide_opened_it()
    assert escapes == []
