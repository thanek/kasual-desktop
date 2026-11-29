import importlib.util
from pathlib import Path

_GENERATOR = Path(__file__).resolve().parents[1] / "packaging" / "firefox-extension" / "kasual_kit_js.py"
_spec = importlib.util.spec_from_file_location("kasual_kit_js", _GENERATOR)
kasual_kit_js = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kasual_kit_js)


def test_qt_alpha_becomes_a_css_fraction():
    assert kasual_kit_js.css_colour("rgba(46, 52, 64, 204)") == "rgba(46, 52, 64, 0.8)"


def test_a_plain_colour_stays_as_it_is():
    assert kasual_kit_js.css_colour("#3b4252") == "#3b4252"


def test_buttons_are_named_by_position_as_the_extension_names_them():
    kit = kasual_kit_js.kit()

    assert kit["faceButtons"]["playstation"]["A"][0] == "✕"
    assert kit["shoulderButtons"]["nintendo"]["LT"] == "ZL"


def test_the_script_defines_the_kit_on_the_extension_namespace():
    assert kasual_kit_js.kit_script().startswith("KasualPad.Kit = Object.freeze(")


def test_the_hint_bar_keeps_the_size_kasual_desktop_gives_it():
    from kasual_kit.hint_bar_geometry import BAR_HEIGHT, CARD_WIDTH, GLYPH_SIZE

    assert kasual_kit_js.kit()["hintBar"] == {"width": CARD_WIDTH, "height": BAR_HEIGHT, "glyphSize": GLYPH_SIZE}
