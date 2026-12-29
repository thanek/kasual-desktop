import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if sys.platform != "win32":
    pytest.skip("the Windows side of the web kiosk", allow_module_level=True)

import web
from bridge_on_windows import VK_ALT, ExtensionStdin, HintBarOverFirefox, WindowsAccessKeys, WindowsPadSource
from kasual_kit.hints import Button, ButtonHint, Hints
from kasual_kit.pad_controls import PadButton
from kasual_kit.pad_frame import PadAnalog, PadFrame


def test_each_tile_gets_its_own_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert web.profile_dir("kasual-web-netflix-com") == \
        tmp_path / "kasual-desktop" / "web-profiles" / "kasual-web-netflix-com"


def test_the_profile_gets_the_settings_and_the_signed_extension(tmp_path):
    signed = tmp_path / "signed.xpi"
    signed.write_bytes(b"xpi")
    web.prepare_profile(tmp_path / "profile", extension=signed)

    assert "media.eme.enabled" in (tmp_path / "profile" / "user.js").read_text()
    assert (tmp_path / "profile" / "extensions" / "kasual-pad@consoledesktop.org.xpi").read_bytes() == b"xpi"


def test_firefox_does_not_offer_to_reopen_previous_tabs(tmp_path):
    web.prepare_profile(tmp_path / "profile")

    assert '"browser.startup.couldRestoreSession.count", -1' in (tmp_path / "profile" / "user.js").read_text()


def test_firefox_hides_its_list_of_saved_logins(tmp_path):
    web.prepare_profile(tmp_path / "profile")

    assert "legacyUserProfileCustomizations.stylesheets\", true" in (tmp_path / "profile" / "user.js").read_text()
    assert "#PopupAutoComplete" in (tmp_path / "profile" / "chrome" / "userChrome.css").read_text()


def test_only_youtube_takes_firefox_for_a_tv(tmp_path):
    settings = {address: web.settings_for(address)
                for address in (None, "https://www.netflix.com", "https://www.youtube.com/tv")}

    assert [address for address, text in settings.items() if "SMART-TV" in text] == ["https://www.youtube.com/tv"]
    assert all("media.eme.enabled" in text for text in settings.values())


def test_firefox_starts_the_bridge_through_its_manifest(tmp_path):
    manifest = json.loads(web.write_bridge_manifest(tmp_path / "host").read_text(encoding="utf-8"))

    assert manifest["allowed_extensions"] == ["kasual-pad@consoledesktop.org"]
    starter = Path(manifest["path"]).read_text(encoding="oem")
    assert "kasual_desktop_bridge.py" in starter
    assert "pythonw" not in starter


@pytest.fixture
def deleted_keys(monkeypatch, tmp_path):
    deleted = []
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(web.winreg, "DeleteKey", lambda _root, key: deleted.append(key))
    return deleted


def test_unregistering_removes_the_bridge_of_this_copy(deleted_keys):
    web.write_bridge_manifest(web.bridge_folder())
    web.unregister_own_bridge()

    assert not web.bridge_folder().exists()
    assert deleted_keys == [r"Software\Mozilla\NativeMessagingHosts\org.consoledesktop.kasual_desktop"]


def test_unregistering_spares_the_bridge_of_another_copy(deleted_keys, monkeypatch):
    web.write_bridge_manifest(web.bridge_folder())
    monkeypatch.setattr(sys, "executable", r"C:\elsewhere\python.exe")
    web.unregister_own_bridge()

    assert web.bridge_folder().exists()
    assert deleted_keys == []


def test_only_a_kiosk_with_an_address_has_a_home_page(monkeypatch):
    monkeypatch.delenv("KASUAL_DESKTOP_HOME_PAGE", raising=False)
    assert web.kiosk_environment("https://example.org")["KASUAL_DESKTOP_HOME_PAGE"] == "https://example.org"
    assert "KASUAL_DESKTOP_HOME_PAGE" not in web.kiosk_environment(None)


class Firefox:
    def __init__(self, in_front):
        self.in_front = in_front

    def is_in_front(self):
        return self.in_front

    def window(self):
        return None


def test_access_keys_are_pressed_with_alt():
    sent = []
    WindowsAccessKeys(lambda: True, lambda _ms, act: act(), lambda key, down: sent.append((key, down))).press(["z", "?"])
    assert sent == [(VK_ALT, True), (ord("Z"), True), (ord("Z"), False), (VK_ALT, False)]


def test_access_keys_never_reach_another_program():
    sent = []
    WindowsAccessKeys(lambda: False, lambda _ms, act: act(), lambda key, down: sent.append(key)).press(["z"])
    assert sent == []


@pytest.fixture
def pad_source(qapp):
    return WindowsPadSource(Firefox(in_front=False), qapp)


def test_firefox_behind_another_window_hears_only_what_was_let_go(pad_source):
    heard = []
    pad_source.on_frame(heard.append)
    pad_source._take(PadFrame(pressed=[PadButton.SOUTH], released=[PadButton.EAST], analogs={PadAnalog.LEFT_X: 1.0}))
    assert heard == [PadFrame(released=[PadButton.EAST], analogs={PadAnalog.LEFT_X: 0.0})]


def test_a_change_of_what_is_in_front_is_told_once(pad_source):
    covered = []
    pad_source.on_kasual_desktop_in_front(covered.append)
    pad_source._announce_a_new_foreground()
    pad_source._announce_a_new_foreground()
    pad_source._firefox.in_front = True
    pad_source._announce_a_new_foreground()
    assert covered == [True, False]


def test_the_hint_bar_shows_only_over_firefox_in_front(pad_source, qapp):
    bar = HintBarOverFirefox(pad_source._firefox, pad_source, qapp)
    bar.show_hints(Hints(directions=(), overlay=None, actions=(ButtonHint(Button.A, "OK"),)))
    bar.setVisible(True)
    assert not bar._window.isVisible()
    pad_source._firefox.in_front = True
    pad_source._announce_a_new_foreground()
    assert bar._window.isVisible()
    pad_source._firefox.in_front = False
    pad_source._announce_a_new_foreground()
    assert not bar._window.isVisible()


def test_what_takes_the_messages_lives_as_long_as_they_come(qapp, qtbot):
    taken = []

    class Messages:
        def take(self, chunk):
            taken.append(chunk)

    chunks = [b"", b"second", b"first"]
    stdin = ExtensionStdin(chunks.pop, qapp)
    stdin.read_on_its_own_thread(Messages().take)

    qtbot.waitUntil(lambda: taken == [b"first", b"second"], timeout=2000)
