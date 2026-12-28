import os
import re
import shutil

from kasual_kit.signed_pad_extension import SIGNED_PAD_EXTENSION

_SNAP_PREFIX = "/snap/"
_SNAP_FIREFOX = b"/snap/bin/firefox"
_SCRIPT_HEAD_BYTES = 4096
_LAUNCHED_FIREFOX = re.compile(rb"(/[\w./+-]+)/firefox\b")
_MOZILLA_SIGNATURE = "libxul.so.sig"


def firefox_cannot_load_the_pad_extension() -> bool:
    return firefox_is_a_snap() or (
        firefox_is_mozillas_own_build() and not SIGNED_PAD_EXTENSION.is_file())


def pad_extension_for_the_profile() -> str | None:
    needs_the_signed_one = firefox_is_mozillas_own_build() and SIGNED_PAD_EXTENSION.is_file()
    return str(SIGNED_PAD_EXTENSION) if needs_the_signed_one else None


def firefox_is_a_snap() -> bool:
    real = _real_firefox()
    if real is None:
        return False
    if real.startswith(_SNAP_PREFIX):
        return True
    return _SNAP_FIREFOX in _script_head(real)


def firefox_is_mozillas_own_build() -> bool:
    real = _real_firefox()
    if real is None:
        return False
    return any(os.path.isfile(os.path.join(directory, _MOZILLA_SIGNATURE))
               for directory in _install_directories(real))


def _real_firefox() -> str | None:
    found = shutil.which("firefox")
    return None if found is None else os.path.realpath(found)


def _install_directories(real: str) -> list[str]:
    launched = [match.decode(errors="ignore")
                for match in _LAUNCHED_FIREFOX.findall(_script_head(real))]
    return [os.path.dirname(real), *launched]


def _script_head(path: str) -> bytes:
    try:
        with open(path, "rb") as launcher:
            head = launcher.read(_SCRIPT_HEAD_BYTES)
    except OSError:
        return b""
    return head if head.startswith(b"#!") else b""
