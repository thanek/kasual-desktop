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


def test_firefox_is_the_kiosk_only_when_the_kiosk_launcher_says_so(monkeypatch):
    from kasual_desktop_bridge import firefox_is_the_kasual_desktop_kiosk

    monkeypatch.setenv("KASUAL_DESKTOP_KIOSK", "1")
    assert firefox_is_the_kasual_desktop_kiosk()
    monkeypatch.delenv("KASUAL_DESKTOP_KIOSK")
    assert not firefox_is_the_kasual_desktop_kiosk()


def test_the_home_page_is_the_one_the_kiosk_launcher_opened(monkeypatch):
    from kasual_desktop_bridge import kiosk_home_page

    monkeypatch.setenv("KASUAL_DESKTOP_HOME_PAGE", "https://example.org")
    assert kiosk_home_page() == "https://example.org"
    monkeypatch.setenv("KASUAL_DESKTOP_HOME_PAGE", "")
    assert kiosk_home_page() is None
    monkeypatch.delenv("KASUAL_DESKTOP_HOME_PAGE")
    assert kiosk_home_page() is None


def test_messages_from_the_extension_are_read_even_when_split_or_joined():
    from kasual_desktop_bridge import ExtensionMessages

    received = []
    messages = ExtensionMessages(received.append)
    first, second = native_message({"hideHints": True}), native_message({"showHints": {}})
    joined = first + second
    messages.take(joined[:3])
    messages.take(joined[3:10])
    messages.take(joined[10:])

    assert received == [{"hideHints": True}, {"showHints": {}}]


class FakeHintBar:
    def __init__(self):
        self.calls = []

    def show_hints(self, hints):
        self.calls.append(("show", hints))

    def use_family(self, family):
        pass

    def setVisible(self, visible):
        self.calls.append(("visible", visible))

    def keys_used(self):
        self.calls.append(("keys used",))


def test_hints_the_extension_sends_go_to_kasual_desktop():
    from kasual_kit.hints import Button, ButtonHint, Direction, Hints

    from kasual_desktop_bridge import follow_the_extension

    bar = FakeHintBar()
    follow = follow_the_extension(bar, FakeAccessKeys())
    follow({"showHints": {"directions": ["left", "right"], "nav_label": "Przewiń", "overlay": None,
                          "actions": [{"button": "a", "label": "Odtwórz"}]}})
    follow({"hideHints": True})

    assert bar.calls == [
        ("show", Hints(directions=(Direction.LEFT, Direction.RIGHT), overlay=None,
                       actions=(ButtonHint(Button.A, "Odtwórz"),), nav_label="Przewiń")),
        ("visible", True),
        ("visible", False),
    ]


def test_the_keys_the_extension_names_reach_kasual_desktop_with_its_hints():
    from kasual_kit.hints import Button, ButtonHint

    from kasual_desktop_bridge import follow_the_extension

    bar = FakeHintBar()
    follow_the_extension(bar, FakeAccessKeys())({"showHints": {
        "directions": [], "overlay": None,
        "actions": [{"button": "x", "label": "Adres", "key": "Q"}, {"button": "a", "label": "Wybierz"}],
    }})

    assert bar.calls[0][1].actions == (ButtonHint(Button.X, "Adres", "Q"), ButtonHint(Button.A, "Wybierz"))


def test_keys_used_in_firefox_are_reported_to_kasual_desktop():
    from kasual_desktop_bridge import follow_the_extension

    bar = FakeHintBar()
    follow_the_extension(bar, FakeAccessKeys())({"keysUsed": True})

    assert bar.calls == [("keys used",)]


def test_unreadable_hints_from_the_extension_change_nothing():
    from kasual_desktop_bridge import follow_the_extension

    bar = FakeHintBar()
    follow_the_extension(bar, FakeAccessKeys())({"showHints": "garbage"})

    assert bar.calls == []


class FakeAccessKeys:
    def __init__(self, fails: bool = False) -> None:
        self.pressed = []
        self._fails = fails

    def press(self, requested, apart_ms=0):
        if self._fails:
            raise OSError("no /dev/uinput")
        self.pressed.append(requested)
        self.apart_ms = apart_ms


def test_access_keys_from_the_extension_are_pressed():
    from kasual_desktop_bridge import follow_the_extension

    keys = FakeAccessKeys()
    follow_the_extension(FakeHintBar(), keys)({"pressAccessKeys": ["z", "a"]})

    assert keys.pressed == [["z", "a"]]


def test_access_keys_for_several_prompts_are_pressed_apart():
    from kasual_desktop_bridge import follow_the_extension

    keys = FakeAccessKeys()
    follow_the_extension(FakeHintBar(), keys)({"pressAccessKeys": ["a", "a"], "apartMs": 800})

    assert (keys.pressed, keys.apart_ms) == ([["a", "a"]], 800)


def test_access_keys_that_are_not_a_list_are_not_pressed():
    from kasual_desktop_bridge import follow_the_extension

    keys = FakeAccessKeys()
    follow_the_extension(FakeHintBar(), keys)({"pressAccessKeys": "za"})

    assert keys.pressed == []


def test_a_missing_virtual_keyboard_does_not_stop_the_bridge():
    from kasual_desktop_bridge import follow_the_extension

    follow_the_extension(FakeHintBar(), FakeAccessKeys(fails=True))({"pressAccessKeys": ["z"]})


def test_a_kiosk_with_an_address_starts_there(monkeypatch):
    from kasual_desktop_bridge import where_the_kiosk_starts

    monkeypatch.setenv("KASUAL_DESKTOP_KIOSK", "1")
    monkeypatch.setenv("KASUAL_DESKTOP_HOME_PAGE", "https://example.org")

    assert where_the_kiosk_starts() == {"homePage": "https://example.org"}


def test_a_kiosk_without_an_address_starts_on_the_bookmarks(monkeypatch):
    from kasual_desktop_bridge import where_the_kiosk_starts

    monkeypatch.setenv("KASUAL_DESKTOP_KIOSK", "1")
    monkeypatch.delenv("KASUAL_DESKTOP_HOME_PAGE", raising=False)

    assert where_the_kiosk_starts() == {"showBookmarks": True}


def test_firefox_outside_the_kiosk_is_not_sent_anywhere(monkeypatch):
    from kasual_desktop_bridge import where_the_kiosk_starts

    monkeypatch.delenv("KASUAL_DESKTOP_KIOSK", raising=False)
    monkeypatch.delenv("KASUAL_DESKTOP_HOME_PAGE", raising=False)

    assert where_the_kiosk_starts() is None


def test_the_wallpaper_kasual_desktop_saved_goes_to_the_extension_as_a_picture(monkeypatch, tmp_path):
    from kasual_desktop_bridge import wallpaper_of_kasual_desktop

    picture = tmp_path / "wallpaper.jpg"
    picture.write_bytes(b"jpeg")
    monkeypatch.setenv("KASUAL_DESKTOP_WALLPAPER", str(picture))

    assert wallpaper_of_kasual_desktop() == "data:image/jpeg;base64,anBlZw=="


def test_without_a_readable_wallpaper_there_is_none(monkeypatch, tmp_path):
    from kasual_desktop_bridge import wallpaper_of_kasual_desktop

    monkeypatch.setenv("KASUAL_DESKTOP_WALLPAPER", str(tmp_path / "gone.jpg"))
    assert wallpaper_of_kasual_desktop() is None
    monkeypatch.delenv("KASUAL_DESKTOP_WALLPAPER")
    assert wallpaper_of_kasual_desktop() is None


def test_the_paths_of_the_ads_go_to_the_extension():
    from kasual_desktop_bridge import ads_of_youtube

    assert "playerResponse.adPlacements" in ads_of_youtube()


def test_unreadable_paths_of_the_ads_leave_the_ads_in(monkeypatch, tmp_path):
    import kasual_desktop_bridge

    broken = tmp_path / "youtube_ads.json"
    broken.write_text("[", encoding="utf-8")
    monkeypatch.setattr(kasual_desktop_bridge, "ADS_OF_YOUTUBE", broken)
    assert kasual_desktop_bridge.ads_of_youtube() == []
