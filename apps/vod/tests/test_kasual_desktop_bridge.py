import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kasual_desktop_bridge import native_message


def test_a_native_message_is_its_length_in_native_byte_order_then_the_json():
    message = native_message({"holdsThePad": True})

    (length,) = struct.unpack("=I", message[:4])

    assert length == len(message) - 4
    assert json.loads(message[4:]) == {"holdsThePad": True}


def test_a_frame_goes_on_as_the_json_kasual_desktop_sent(capsysbinary):
    from kasual_kit.pad_controls import PadButton
    from kasual_kit.pad_frame import PadAnalog, PadFrame

    from kasual_desktop_bridge import pass_the_frame_on

    pass_the_frame_on(PadFrame(pressed=[PadButton.WEST], analogs={PadAnalog.RIGHT_Y: -0.5}))

    message = capsysbinary.readouterr().out
    assert json.loads(message[4:]) == {
        "padFrame": {"pressed": ["WEST"], "released": [], "analogs": {"right_y": -0.5}},
    }


def test_kasual_desktop_is_under_test_only_with_its_test_api_switched_on(monkeypatch):
    from kasual_desktop_bridge import kasual_desktop_is_under_test

    monkeypatch.setenv("KD_TEST_API", "1")
    assert kasual_desktop_is_under_test()
    monkeypatch.setenv("KD_TEST_API", "0")
    assert not kasual_desktop_is_under_test()
    monkeypatch.delenv("KD_TEST_API")
    assert not kasual_desktop_is_under_test()
