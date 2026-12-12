import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(_REPO / 'src'), str(_REPO / 'lib')]

from infrastructure.linux.input import pad_layout  # noqa: E402
from kasual_kit.pad_controls import PadFamily  # noqa: E402

pad_layout._FAMILY_OF_DRIVER = {
    **pad_layout._FAMILY_OF_DRIVER, "": PadFamily.PLAYSTATION, "unknown": PadFamily.PLAYSTATION,
}
