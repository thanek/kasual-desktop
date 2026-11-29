"""KasualDesktopPadSource: frames and the pad family, as Kasual Desktop's signals carry them."""

import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="session bus source is Linux-only")

from kasual_kit.kd_pad_source import KasualDesktopPadSource
from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadFrame


@pytest.fixture
def source(qapp):
    return KasualDesktopPadSource("kasual-test")


def test_frame_signal_reaches_the_handlers(source):
    frames = []
    source.on_frame(frames.append)
    source._receive(PadFrame(pressed=[PadButton.SOUTH]).to_json())
    assert frames == [PadFrame(pressed=[PadButton.SOUTH])]


def test_pad_signal_names_the_family(source):
    families = []
    source.on_family(families.append)
    source._receive_pad('{"pad_family": "nintendo"}')
    assert families == [PadFamily.NINTENDO]


def test_unknown_family_from_a_newer_kasual_desktop_is_ignored(source):
    families = []
    source.on_family(families.append)
    source._receive_pad('{"pad_family": "steam_deck"}')
    assert families == []


def test_holder_signal_says_whether_kasual_desktop_is_in_front(source):
    in_front = []
    source.on_kasual_desktop_in_front(in_front.append)
    source._receive_holder('{"kasual_desktop_holds_it": true}')
    source._receive_holder('{"kasual_desktop_holds_it": false}')
    assert in_front == [True, False]


def test_attach_answer_names_the_family_and_whether_the_pad_comes(source):
    families, fed = [], []
    source.on_family(families.append)
    source.on_fed(fed.append)
    source._receive_attach_answer('{"version": 1, "pad_family": "playstation", "feeds_pad": true}')
    assert families == [PadFamily.PLAYSTATION]
    assert fed == [True]


def test_an_older_kasual_desktop_does_not_say_it_feeds_the_pad(source):
    fed = []
    source.on_fed(fed.append)
    source._receive_attach_answer('{"version": 1, "pad_family": "xbox"}')
    assert fed == [False]
