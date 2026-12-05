import importlib.util
from pathlib import Path

_GENERATOR = Path(__file__).resolve().parents[1] / "packaging" / "firefox-extension" / "kasual_kit_js.py"
_spec = importlib.util.spec_from_file_location("kasual_kit_js", _GENERATOR)
kasual_kit_js = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kasual_kit_js)


def test_the_script_defines_the_kit_on_the_extension_namespace():
    assert kasual_kit_js.kit_script().startswith("KasualPad.Kit = Object.freeze(")


def test_the_page_leaves_room_for_the_hint_bar_kasual_desktop_draws():
    from kasual_kit.hint_bar_geometry import BAR_HEIGHT

    assert kasual_kit_js.kit()["hintBar"] == {"height": BAR_HEIGHT}
