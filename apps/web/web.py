"""Opens the web kiosk on Windows, the counterpart of web.sh."""

import ctypes
import json
import logging
import os
import shutil
import subprocess
import sys
import winreg
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "lib"))

from kasual_kit.firefox_on_windows import installed_firefox
from kasual_kit.signed_pad_extension import SIGNED_PAD_EXTENSION

START_PAGE = "data:text/html,<body bgcolor=black>"
BROWSER_WINDOW_NAME = "kasual-web"
YOUTUBE_FOR_TVS = "https://www.youtube.com/tv"
BRIDGE_NAME = "org.consoledesktop.kasual_desktop"
EXTENSION_ID = "kasual-pad@consoledesktop.org"
_BRIDGE_KEY = rf"Software\Mozilla\NativeMessagingHosts\{BRIDGE_NAME}"
_STARTER_NAME = "kasual_desktop_bridge.bat"
_EXTENDED_LIMIT_INFORMATION = 9
_KILL_ON_JOB_CLOSE = 0x2000

logger = logging.getLogger(__name__)


class _BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", wintypes.LARGE_INTEGER),
                ("PerJobUserTimeLimit", wintypes.LARGE_INTEGER),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BasicLimits),
                ("IoInfo", ctypes.c_ulonglong * 6),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t)]


def local_data() -> Path:
    return Path(os.environ["LOCALAPPDATA"])


def profile_dir(window_name: str) -> Path:
    data = Path(os.environ.get("XDG_DATA_HOME") or local_data())
    return data / "kasual-desktop" / "web-profiles" / window_name


def settings_for(address: str | None) -> str:
    files = ["user.js", "as_a_tv.js"] if address == YOUTUBE_FOR_TVS else ["user.js"]
    return "".join((HERE / file).read_text(encoding="utf-8") for file in files)


def prepare_profile(profile: Path, address: str | None = None, extension: Path = SIGNED_PAD_EXTENSION) -> None:
    extensions = profile / "extensions"
    extensions.mkdir(parents=True, exist_ok=True)
    (profile / "user.js").write_text(settings_for(address), encoding="utf-8")
    styles = profile / "chrome"
    styles.mkdir(exist_ok=True)
    shutil.copyfile(HERE / "userChrome.css", styles / "userChrome.css")
    if extension.is_file():
        shutil.copyfile(extension, extensions / f"{EXTENSION_ID}.xpi")
    else:
        logger.warning("No signed Kasual Desktop Pad in %s: the pad will not drive the pages", extension)


def bridge_folder() -> Path:
    return local_data() / "kasual-desktop" / "native-messaging"


def _starter_text() -> str:
    return (f'@"{sys.executable.replace("pythonw.exe", "python.exe")}" '
            f'"{HERE / "kasual_desktop_bridge.py"}" %*\n')


def write_bridge_manifest(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    starter = folder / _STARTER_NAME
    starter.write_text(_starter_text(), encoding="oem")
    manifest = folder / f"{BRIDGE_NAME}.json"
    manifest.write_text(json.dumps({
        "name": BRIDGE_NAME,
        "description": "Kasual Desktop, for the Kasual Desktop Pad extension",
        "path": str(starter),
        "type": "stdio",
        "allowed_extensions": [EXTENSION_ID],
    }, indent=2), encoding="utf-8")
    return manifest


def register_bridge() -> None:
    manifest = write_bridge_manifest(bridge_folder())
    winreg.SetValue(winreg.HKEY_CURRENT_USER, _BRIDGE_KEY, winreg.REG_SZ, str(manifest))


def starts_this_copy(starter: Path) -> bool:
    return starter.is_file() and starter.read_text(encoding="oem").casefold() == _starter_text().casefold()


def unregister_own_bridge() -> None:
    if not starts_this_copy(bridge_folder() / _STARTER_NAME):
        return
    shutil.rmtree(bridge_folder())
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _BRIDGE_KEY)
    except FileNotFoundError:
        logger.info("The bridge was not registered")


def end_with_this_process(firefox: subprocess.Popen) -> None:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    job = wintypes.HANDLE(kernel32.CreateJobObjectW(None, None))
    limits = _ExtendedLimits()
    limits.BasicLimitInformation.LimitFlags = _KILL_ON_JOB_CLOSE
    tied = (kernel32.SetInformationJobObject(job, _EXTENDED_LIMIT_INFORMATION,
                                             ctypes.byref(limits), ctypes.sizeof(limits))
            and kernel32.AssignProcessToJobObject(job, wintypes.HANDLE(int(firefox._handle))))
    if not tied:
        logger.warning("Firefox may outlive its tile: %s", ctypes.WinError(ctypes.get_last_error()))


def kiosk_environment(address: str | None) -> dict[str, str]:
    environment = {**os.environ, "KASUAL_DESKTOP_KIOSK": "1"}
    if address:
        environment["KASUAL_DESKTOP_HOME_PAGE"] = address
    return environment


def main() -> int:
    address = sys.argv[1] if len(sys.argv) > 1 else None
    firefox = installed_firefox()
    if firefox is None:
        logger.error("Firefox is not installed")
        return 1
    profile = profile_dir(os.environ.get("KASUAL_DESKTOP_WINDOW_CLASS") or BROWSER_WINDOW_NAME)
    prepare_profile(profile, address)
    register_bridge()
    running = subprocess.Popen([firefox, "--wait-for-browser", "--no-remote", "--profile", str(profile),
                                "--kiosk", address or START_PAGE], env=kiosk_environment(address))
    end_with_this_process(running)
    return running.wait()


if __name__ == "__main__":
    sys.exit(main())
