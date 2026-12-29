import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="web.sh is the Linux launcher")

LAUNCHER = Path(__file__).resolve().parents[1] / "web.sh"


@pytest.fixture
def open_kiosk(tmp_path):
    programs = tmp_path / "bin"
    programs.mkdir()
    firefox = programs / "firefox"
    firefox.write_text("#!/bin/sh\n")
    firefox.chmod(0o755)

    def run(*address: str, **environment: str) -> Path:
        inherited = {name: value for name, value in os.environ.items() if not name.startswith("KASUAL_DESKTOP_")}
        subprocess.run([LAUNCHER, *address], check=True, env={
            **inherited, "PATH": f"{programs}:{os.environ['PATH']}", "XDG_DATA_HOME": str(tmp_path), **environment})
        return tmp_path / "kasual-desktop" / "web-profiles" / "kasual-web"

    return run


@pytest.fixture
def signed(tmp_path):
    extension = tmp_path / "signed.xpi"
    extension.write_bytes(b"signed")
    return extension


def in_profile(profile: Path) -> Path:
    return profile / "extensions" / "kasual-pad@consoledesktop.org.xpi"


def test_the_profile_gets_the_settings(open_kiosk):
    assert "media.eme.enabled" in (open_kiosk() / "user.js").read_text()


def test_only_youtube_takes_firefox_for_a_tv(open_kiosk):
    assert "SMART-TV" in (open_kiosk("https://www.youtube.com/tv") / "user.js").read_text()
    assert "SMART-TV" not in (open_kiosk("https://www.netflix.com") / "user.js").read_text()


def test_firefox_does_not_offer_to_reopen_previous_tabs(open_kiosk):
    assert '"browser.startup.couldRestoreSession.count", -1' in (open_kiosk() / "user.js").read_text()


def test_firefox_hides_its_list_of_saved_logins(open_kiosk):
    profile = open_kiosk()
    assert "legacyUserProfileCustomizations.stylesheets\", true" in (profile / "user.js").read_text()
    assert "#PopupAutoComplete" in (profile / "chrome" / "userChrome.css").read_text()


def test_the_profile_gets_the_signed_extension_it_was_given(open_kiosk, signed):
    profile = open_kiosk(KASUAL_DESKTOP_PAD_EXTENSION=str(signed))
    assert in_profile(profile).read_bytes() == b"signed"


def test_a_newer_signed_extension_replaces_the_one_in_the_profile(open_kiosk, signed):
    open_kiosk(KASUAL_DESKTOP_PAD_EXTENSION=str(signed))
    signed.write_bytes(b"newer")
    profile = open_kiosk(KASUAL_DESKTOP_PAD_EXTENSION=str(signed))
    assert in_profile(profile).read_bytes() == b"newer"


def test_a_signed_extension_does_not_stay_to_hide_the_systems(open_kiosk, signed):
    open_kiosk(KASUAL_DESKTOP_PAD_EXTENSION=str(signed))
    assert not in_profile(open_kiosk()).exists()
