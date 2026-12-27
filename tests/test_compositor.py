"""Tests for compositor detection."""

import socket
import sys
import tempfile

from pathlib import Path

import pytest

from infrastructure.linux.compositor import Compositor, detect_compositor

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Linux compositor detection")

_ENV_VARS = (
    "KDE_FULL_SESSION",
    "XDG_CURRENT_DESKTOP",
    "XDG_SESSION_DESKTOP",
    "SWAYSOCK",
    "HYPRLAND_INSTANCE_SIGNATURE",
)


@pytest.fixture
def clean_env(monkeypatch):
    for var in _ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    return monkeypatch


@pytest.fixture
def short_tmp_path():
    # AF_UNIX paths cap at ~104 bytes on macOS and pytest's tmp_path alone
    # already exceeds that, so bind sockets under /tmp instead.
    with tempfile.TemporaryDirectory(dir="/tmp") as path:
        yield Path(path)


@pytest.fixture
def live_sway_socket(clean_env, short_tmp_path):
    socket_path = short_tmp_path / "sway-ipc.sock"
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(socket_path))
        clean_env.setenv("SWAYSOCK", str(socket_path))
        yield


@pytest.fixture
def live_hyprland_socket(clean_env, short_tmp_path):
    signature = "abc123"
    socket_dir = short_tmp_path / "hypr" / signature
    socket_dir.mkdir(parents=True)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(socket_dir / ".socket.sock"))
        clean_env.setenv("XDG_RUNTIME_DIR", str(short_tmp_path))
        clean_env.setenv("HYPRLAND_INSTANCE_SIGNATURE", signature)
        yield


class TestDetectCompositor:
    def test_kde_from_full_session(self, clean_env):
        clean_env.setenv("KDE_FULL_SESSION", "true")
        assert detect_compositor() is Compositor.KDE

    def test_kde_from_current_desktop(self, clean_env):
        clean_env.setenv("XDG_CURRENT_DESKTOP", "KDE")
        assert detect_compositor() is Compositor.KDE

    def test_kde_current_desktop_case_insensitive(self, clean_env):
        clean_env.setenv("XDG_CURRENT_DESKTOP", "plasma:kde")
        assert detect_compositor() is Compositor.KDE

    def test_gnome_from_current_desktop(self, clean_env):
        clean_env.setenv("XDG_CURRENT_DESKTOP", "GNOME")
        assert detect_compositor() is Compositor.GNOME

    def test_gnome_ubuntu_variant(self, clean_env):
        clean_env.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")
        assert detect_compositor() is Compositor.GNOME

    def test_cosmic_from_current_desktop(self, clean_env):
        clean_env.setenv("XDG_CURRENT_DESKTOP", "COSMIC")
        assert detect_compositor() is Compositor.COSMIC

    def test_cinnamon_from_current_desktop(self, clean_env):
        clean_env.setenv("XDG_CURRENT_DESKTOP", "X-Cinnamon")
        assert detect_compositor() is Compositor.CINNAMON

    def test_nested_sway_under_cosmic_is_sway(self, clean_env, live_sway_socket):
        clean_env.setenv("XDG_CURRENT_DESKTOP", "COSMIC")
        assert detect_compositor() is Compositor.SWAY

    def test_sway(self, live_sway_socket):
        assert detect_compositor() is Compositor.SWAY

    def test_hyprland(self, live_hyprland_socket):
        assert detect_compositor() is Compositor.HYPRLAND

    def test_nested_sway_under_kde_is_sway(self, clean_env, live_sway_socket):
        # A nested wlroots compositor inherits KDE_FULL_SESSION from its parent
        # session; its own socket handle is the truthful signal, so it wins.
        clean_env.setenv("KDE_FULL_SESSION", "true")
        clean_env.setenv("XDG_CURRENT_DESKTOP", "KDE")
        assert detect_compositor() is Compositor.SWAY

    def test_nested_hyprland_under_kde_is_hyprland(self, clean_env, live_hyprland_socket):
        clean_env.setenv("KDE_FULL_SESSION", "true")
        clean_env.setenv("XDG_CURRENT_DESKTOP", "KDE")
        assert detect_compositor() is Compositor.HYPRLAND

    def test_stale_swaysock_does_not_shadow_gnome(self, clean_env, tmp_path):
        # Sway's packaging imports SWAYSOCK into the systemd user manager, which
        # outlives the session and hands the dead path to the next one.
        clean_env.setenv("SWAYSOCK", str(tmp_path / "sway-ipc.gone.sock"))
        clean_env.setenv("XDG_CURRENT_DESKTOP", "GNOME")
        assert detect_compositor() is Compositor.GNOME

    def test_stale_hyprland_signature_does_not_shadow_kde(self, clean_env, tmp_path):
        clean_env.setenv("XDG_RUNTIME_DIR", str(tmp_path))
        clean_env.setenv("HYPRLAND_INSTANCE_SIGNATURE", "long-gone")
        clean_env.setenv("KDE_FULL_SESSION", "true")
        assert detect_compositor() is Compositor.KDE

    def test_stale_swaysock_alone_is_unknown(self, clean_env, tmp_path):
        clean_env.setenv("SWAYSOCK", str(tmp_path / "sway-ipc.gone.sock"))
        assert detect_compositor() is Compositor.UNKNOWN

    def test_regular_file_at_swaysock_is_not_a_session(self, clean_env, tmp_path):
        impostor = tmp_path / "sway-ipc.sock"
        impostor.write_text("")
        clean_env.setenv("SWAYSOCK", str(impostor))
        assert detect_compositor() is Compositor.UNKNOWN

    def test_unknown_when_nothing_set(self, clean_env):
        assert detect_compositor() is Compositor.UNKNOWN

    def test_labwc_from_raspberry_pi_session_name(self, clean_env):
        clean_env.setenv("XDG_CURRENT_DESKTOP", "LXDE-pi-labwc")
        assert detect_compositor() is Compositor.LABWC

    def test_wayfire_from_session_desktop(self, clean_env):
        clean_env.setenv("XDG_SESSION_DESKTOP", "LXDE-pi-wayfire")
        assert detect_compositor() is Compositor.WAYFIRE

    def test_labwc_nested_under_kde_is_kde(self, clean_env):
        # KDE_FULL_SESSION comes from the outer session, and only the outer one
        # owns the windows Kasual manages.
        clean_env.setenv("KDE_FULL_SESSION", "true")
        clean_env.setenv("XDG_SESSION_DESKTOP", "labwc")
        assert detect_compositor() is Compositor.KDE
