"""Tests for telling an X11 session from a Wayland one."""

import socket
import sys
import tempfile
from pathlib import Path

import pytest

if sys.platform == "win32":
    pytest.skip("Linux sessions", allow_module_level=True)

from infrastructure.linux.x11_session import in_an_x11_session, let_qt_draw_on_x11


@pytest.fixture
def runtime_dir():
    with tempfile.TemporaryDirectory(dir="/tmp") as path:
        yield Path(path)


@pytest.fixture
def x11_env(monkeypatch, runtime_dir):
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime_dir))
    monkeypatch.setenv("QT_QPA_PLATFORM", "wayland")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_SOCKET", raising=False)
    return monkeypatch


def _listen(path: Path) -> socket.socket:
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(path))
    listener.listen()
    return listener


def test_a_display_without_a_wayland_server_is_x11(x11_env):
    assert in_an_x11_session()


def test_a_wayland_session_with_xwayland_is_not(x11_env, runtime_dir):
    x11_env.setenv("WAYLAND_DISPLAY", "wayland-1")
    with _listen(runtime_dir / "wayland-1"):
        assert not in_an_x11_session()


def test_the_default_wayland_socket_counts_without_the_variable(x11_env, runtime_dir):
    with _listen(runtime_dir / "wayland-0"):
        assert not in_an_x11_session()


def test_a_socket_an_earlier_wayland_session_left_does_not_count(x11_env, runtime_dir):
    x11_env.setenv("WAYLAND_DISPLAY", "wayland-0")
    _listen(runtime_dir / "wayland-0").close()
    assert in_an_x11_session()


def test_no_display_at_all_is_not_x11(x11_env):
    x11_env.delenv("DISPLAY")
    assert not in_an_x11_session()


def test_offscreen_needs_no_session(x11_env):
    x11_env.setenv("QT_QPA_PLATFORM", "offscreen")
    assert not in_an_x11_session()


def test_the_message_survives_a_restart_that_rescales_it(x11_env):
    environ = {"QT_QPA_PLATFORM": "wayland"}
    let_qt_draw_on_x11(environ)
    x11_env.setenv("QT_QPA_PLATFORM", environ["QT_QPA_PLATFORM"])
    assert in_an_x11_session()
