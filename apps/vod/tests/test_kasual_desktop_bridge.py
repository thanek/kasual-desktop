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
