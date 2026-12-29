"""HintBarWidget draws the glyphs of the pad in the player's hands."""

import pytest
from PyQt6.QtWidgets import QLabel

from PyQt6.QtWidgets import QWidget

from kasual_kit.menu_shortcut import MenuShortcut
from kasual_kit.hint_bar import BAR_HEIGHT, CARD_WIDTH, BottomDock, HintBarLook, HintBarWidget
from kasual_kit.hints import Button, ButtonHint, Direction, Hints
from kasual_kit.glyph_set import KEYBOARD
from kasual_kit.pad_controls import PadFamily
from kasual_kit.pygame_layout import family_from_name

HINTS = Hints(
    directions=(Direction.LEFT, Direction.RIGHT),
    overlay=ButtonHint(Button.HOME, "Menu"),
    actions=(ButtonHint(Button.A, "Open"), ButtonHint(Button.X, "Sort"), ButtonHint(Button.Y, "Home")),
    bumpers=(ButtonHint(Button.LB, "File"), ButtonHint(Button.RB, "File")),
)


@pytest.fixture
def bar(qapp):
    widget = HintBarWidget(translate=lambda label: label.upper())
    yield widget
    widget.deleteLater()


def texts(bar):
    return [label.text() for label in bar.findChildren(QLabel)
            if label.text() and label.isVisibleTo(bar)]


@pytest.mark.parametrize("family, south, west, north, left_bumper", [
    (PadFamily.XBOX, "A", "X", "Y", "LB"),
    (PadFamily.PLAYSTATION, "✕", "□", "△", "L1"),
    (PadFamily.NINTENDO, "B", "Y", "X", "L"),
])
def test_glyphs_follow_the_family(bar, family, south, west, north, left_bumper):
    bar.use_family(family)
    assert [bar.glyph_text(b) for b in (Button.A, Button.X, Button.Y, Button.LB)] == [
        south, west, north, left_bumper]


def test_switching_family_redraws_what_is_shown(bar):
    bar.show_hints(HINTS)
    bar.use_family(PadFamily.PLAYSTATION)
    assert "✕" in texts(bar)
    assert "A" not in texts(bar)


def test_labels_go_through_the_translation(bar):
    bar.show_hints(HINTS)
    assert {"OPEN", "SORT", "HOME", "FILE", "MENU", "NAVIGATE"} <= set(texts(bar))


def test_no_overlay_hint_is_fine(bar):
    bar.show_hints(Hints(directions=(), overlay=None, actions=(ButtonHint(Button.B, "Close"),)))
    assert "CLOSE" in texts(bar)


@pytest.mark.parametrize("name, family", [
    ("PS4 Controller", PadFamily.PLAYSTATION),
    ("DualSense Wireless Controller", PadFamily.PLAYSTATION),
    ("Nintendo Switch Pro Controller", PadFamily.NINTENDO),
    ("Xbox Series X Controller", PadFamily.XBOX),
    ("8BitDo Ultimate", PadFamily.XBOX),
])
def test_sdl_names_tell_the_family(name, family):
    assert family_from_name(name) is family


@pytest.mark.parametrize("margin_env, margin", [("32", 32), (None, 10), ("nonsense", 10)])
def test_dock_keeps_kasual_desktops_distance_from_the_bottom(qapp, monkeypatch, margin_env, margin):
    if margin_env is None:
        monkeypatch.delenv("KD_HINT_BAR_MARGIN", raising=False)
    else:
        monkeypatch.setenv("KD_HINT_BAR_MARGIN", margin_env)
    host = QWidget()
    host.resize(1600, 900)
    bar = HintBarWidget()
    BottomDock(bar, host)
    assert bar.geometry().bottom() + 1 == 900 - margin
    assert bar.height() == BAR_HEIGHT
    assert bar.geometry().center().x() in (799, 800)
    host.deleteLater()


TRIGGER_HINTS = Hints(directions=(), overlay=None, actions=(),
                      triggers=(ButtonHint(Button.LT, "Zoom"), ButtonHint(Button.RT, "Zoom")))


def test_trigger_pair_shares_one_label(bar):
    bar.show_hints(TRIGGER_HINTS)
    assert texts(bar) == ["LT", "RT", "ZOOM"]


def test_a_bar_without_room_leaves_the_triggers_out(qapp):
    narrow = HintBarWidget(shows_triggers=False)
    narrow.show_hints(TRIGGER_HINTS)
    assert texts(narrow) == []
    narrow.deleteLater()


ZOOMING = Hints(
    directions=(), overlay=None, actions=(),
    triggers=(ButtonHint(Button.LT, "Zoom"), ButtonHint(Button.RT, "Zoom")),
)


def test_triggers_can_be_asked_for_where_the_bar_leaves_them_out(qapp):
    widget = HintBarWidget(shows_triggers=False)
    widget.show_hints(ZOOMING)
    assert "Zoom" not in texts(widget)
    widget.show_hints(ZOOMING, shows_triggers=True)
    assert "Zoom" in texts(widget)
    widget.deleteLater()


def test_the_bar_wears_the_look_it_is_given(qapp):
    look = HintBarLook(background="#36363a", text="#e8e8e8", glyph="#48484c", radius=18)
    widget = HintBarWidget(look=look)
    widget.use_family(PadFamily.PLAYSTATION)
    widget.show_hints(HINTS)
    styles = " ".join(label.styleSheet() for label in widget.findChildren(QLabel))
    assert ("#36363a" in widget.styleSheet(), "18px" in widget.styleSheet(),
            "#e8e8e8" in styles, "#48484c" in styles) == (True, True, True, True)
    widget.deleteLater()


KEYBOARD_HINTS = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=ButtonHint(Button.HOME, "Menu"),
    actions=(ButtonHint(Button.A, "Open"), ButtonHint(Button.Y, "Options"), ButtonHint(Button.B, "Back")),
    bumpers=(ButtonHint(Button.LB, "Section"), ButtonHint(Button.RB, "Section")),
)


def test_the_keyboard_shows_the_keys_that_stand_in_for_the_buttons(bar):
    bar.use_family(KEYBOARD)
    assert [bar.glyph_text(b) for b in (Button.A, Button.B, Button.Y, Button.LB, Button.RB,
                                        Button.LT, Button.RT)] == [
        "Enter", "Esc", "Space", "[", "]", "-", "="]


def test_switching_to_the_keyboard_redraws_what_is_shown(bar):
    bar.show_hints(KEYBOARD_HINTS)
    bar.use_family(KEYBOARD)
    assert {"Enter", "Space", "Esc", "[", "]"} <= set(texts(bar))
    assert "A" not in texts(bar)


def test_a_button_without_a_key_keeps_the_glyph_of_the_pad(bar):
    bar.use_family(PadFamily.PLAYSTATION)
    bar.use_family(KEYBOARD)
    bar.show_hints(HINTS)
    assert {"Enter", "Space", "□"} <= set(texts(bar))


def test_an_apps_hints_keep_the_pad_glyphs_since_its_keys_are_its_own(bar):
    bar.use_family(KEYBOARD)
    bar.show_hints(HINTS, keys_are_ours=False)
    assert {"A", "X", "Y", "LB"} <= set(texts(bar))
    assert "Enter" not in texts(bar)


APP_HINTS_WITH_KEYS = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=ButtonHint(Button.HOME, "Menu"),
    actions=(ButtonHint(Button.A, "Select", "Enter"), ButtonHint(Button.X, "Address", "Q"),
             ButtonHint(Button.START, "Menu", "Menu")),
    bumpers=(ButtonHint(Button.LB, "History", "["), ButtonHint(Button.RB, "History", "]")),
)


def test_an_app_that_names_its_keys_gets_them_drawn_on_the_keyboard(bar):
    bar.use_family(KEYBOARD)
    bar.show_hints(APP_HINTS_WITH_KEYS, keys_are_ours=False)
    assert {"Enter", "Q", "Menu", "[", "]"} <= set(texts(bar))
    assert {"A", "X", "LB"}.isdisjoint(texts(bar))


def test_an_app_that_names_its_keys_keeps_the_pad_glyphs_on_the_pad(bar):
    bar.show_hints(APP_HINTS_WITH_KEYS, keys_are_ours=False)
    assert {"A", "X", "LB"} <= set(texts(bar))
    assert "Q" not in texts(bar)


def test_a_hint_for_the_pad_only_is_left_out_for_the_keyboard(bar):
    bar.show_hints(Hints(directions=(), overlay=None, actions=(
        ButtonHint(Button.A, "Select"), ButtonHint(Button.Y, "Options", pad_only=True))))
    assert {"SELECT", "OPTIONS"} <= set(texts(bar))
    bar.use_family(KEYBOARD)
    assert "SELECT" in texts(bar)
    assert "OPTIONS" not in texts(bar)


HOLD_LB_DOWN = MenuShortcut((Button.LB, Direction.DOWN), is_hold=True)
ONLY_THE_MENU = Hints(directions=(), overlay=ButtonHint(Button.HOME, "Menu"), actions=())


def test_the_menu_shortcut_stands_in_for_home(bar):
    bar.show_hints(ONLY_THE_MENU)
    assert texts(bar) == ["MENU"]
    bar.use_menu_shortcut(MenuShortcut((Button.LB, Button.R3)))
    assert texts(bar) == ["LB", "+", "R3", "MENU"]


def test_a_hold_is_marked(bar):
    bar.show_hints(ONLY_THE_MENU)
    bar.use_menu_shortcut(MenuShortcut((Button.L3,)))
    width_of_a_press = bar.sizeHint().width()
    bar.use_menu_shortcut(MenuShortcut((Button.L3,), is_hold=True))
    assert bar.sizeHint().width() > width_of_a_press


def test_the_menu_shortcut_keeps_the_pad_glyphs_when_the_keyboard_is_in_use(bar):
    bar.use_family(KEYBOARD)
    bar.use_menu_shortcut(HOLD_LB_DOWN)
    bar.show_hints(KEYBOARD_HINTS)
    assert "LB" in texts(bar)


def test_a_long_shortcut_widens_the_bar_instead_of_cutting_the_hints(qapp):
    host = QWidget()
    host.resize(1600, 900)
    widget = HintBarWidget()
    BottomDock(widget, host)
    host.show()
    crowded = Hints(
        directions=tuple(Direction), overlay=ButtonHint(Button.HOME, "Show/Hide menu"),
        actions=(ButtonHint(Button.A, "Select " * 4), ButtonHint(Button.B, "Back " * 4)))
    widget.show_hints(crowded)
    widget.use_menu_shortcut(MenuShortcut((Button.LB, Button.RB, Button.L3), is_hold=True))
    qapp.processEvents()
    assert CARD_WIDTH < widget.width() == widget.width_that_fits()
    host.deleteLater()
