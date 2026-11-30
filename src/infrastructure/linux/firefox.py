import os
import shutil

_SNAP_PREFIX = "/snap/"
_SNAP_FIREFOX = b"/snap/bin/firefox"
_SCRIPT_HEAD_BYTES = 4096


def firefox_is_a_snap() -> bool:
    found = shutil.which("firefox")
    if found is None:
        return False
    real = os.path.realpath(found)
    if real.startswith(_SNAP_PREFIX):
        return True
    return _hands_over_to_the_snap(real)


def _hands_over_to_the_snap(path: str) -> bool:
    try:
        with open(path, "rb") as launcher:
            head = launcher.read(_SCRIPT_HEAD_BYTES)
    except OSError:
        return False
    return head.startswith(b"#!") and _SNAP_FIREFOX in head
