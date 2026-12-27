"""Tests for reading and watching the accent colour of Windows."""

import sys
import uuid

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows registry")

if sys.platform == "win32":
    import winreg

    from infrastructure.windows.display.accent import WindowsAccent, accent_from


@pytest.fixture
def key_path():
    path = rf"Software\Kasual Desktop Test {uuid.uuid4()}"
    winreg.CreateKey(winreg.HKEY_CURRENT_USER, path).Close()
    yield path
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


def _set_accent(path, value):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "AccentColor", 0, winreg.REG_DWORD, value)


def test_the_registry_keeps_blue_before_red():
    assert accent_from(0xFFD47800) == "#0078d4"


@pytest.mark.parametrize("unreadable", [None, "blue", b"\x00"])
def test_an_unreadable_accent_is_none(unreadable):
    assert accent_from(unreadable) is None


def test_no_accent_in_the_registry_is_none(qapp, key_path):
    assert WindowsAccent(key_path=key_path).accent() is None


def test_every_new_accent_is_announced(qapp, qtbot, key_path):
    accent, seen = WindowsAccent(key_path=key_path), []
    accent.on_change(lambda: seen.append(accent.accent()))
    _set_accent(key_path, 0xFFD47800)
    qtbot.waitUntil(lambda: seen == ["#0078d4"], timeout=2000)
    _set_accent(key_path, 0xFF0000FF)
    qtbot.waitUntil(lambda: seen == ["#0078d4", "#ff0000"], timeout=2000)
