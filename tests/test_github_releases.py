import io
from unittest.mock import patch
from urllib.error import URLError

import pytest

from infrastructure.common.catalog.preferences import DesktopUpdateMemory
from infrastructure.common.updates.github_releases import GitHubReleases

_URLOPEN = "infrastructure.common.updates.github_releases.urllib.request.urlopen"


def test_the_tag_of_the_latest_release_is_its_version():
    with patch(_URLOPEN, return_value=io.BytesIO(b'{"tag_name": "v1.6.0"}')) as urlopen:
        assert GitHubReleases().latest_version() == "1.6.0"
    assert urlopen.call_args.args[0].full_url.endswith("/thanek/kasual-desktop/releases/latest")


@pytest.mark.parametrize("answer", [b"", b"[]", b"{}", b'{"tag_name": null}'])
def test_an_answer_that_makes_no_sense_tells_nothing(answer):
    with patch(_URLOPEN, return_value=io.BytesIO(answer)):
        assert GitHubReleases().latest_version() is None


@pytest.mark.parametrize("trouble", [URLError("no network"), TimeoutError()])
def test_without_the_network_it_tells_nothing(trouble):
    with patch(_URLOPEN, side_effect=trouble):
        assert GitHubReleases().latest_version() is None


def test_the_check_is_remembered_and_the_notices_are_on_until_turned_off(tmp_path, monkeypatch):
    monkeypatch.setattr("infrastructure.common.catalog.preferences.config_root", lambda: tmp_path)
    assert (DesktopUpdateMemory().is_enabled(), DesktopUpdateMemory().checked_at()) == (True, None)
    DesktopUpdateMemory().remember_check(12.5, "1.6.0")
    DesktopUpdateMemory().set_announced("1.6.0")
    DesktopUpdateMemory().set_enabled(False)
    memory = DesktopUpdateMemory()
    assert (memory.is_enabled(), memory.checked_at(), memory.latest(), memory.announced()) == (
        False, 12.5, "1.6.0", "1.6.0")
