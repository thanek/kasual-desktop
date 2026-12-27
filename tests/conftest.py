import gc
import os
import sys
from unittest.mock import MagicMock, patch

# Offscreen backend — works without a display (CI, Xvfb, etc.).
# Forced rather than defaulted: a COSMIC session exports QT_QPA_PLATFORM itself
# ("wayland;xcb"), and honouring that makes every widget test flash a real window
# on the developer's screen. KD_TEST_PLATFORM is the deliberate way to ask for a
# real platform instead.
os.environ["QT_QPA_PLATFORM"] = os.environ.get("KD_TEST_PLATFORM", "offscreen")

# Mock evdev on platforms where it's not available (Windows). The Linux gamepad
# watcher imports evdev at module level; many tests use the mock_gamepad fixture
# which imports GamepadWatcher. Without this mock, every test using mock_gamepad
# would fail with ModuleNotFoundError on Windows. The apps' conftest.py files
# already do the same thing.
try:
    import evdev  # noqa: F401
except ImportError:
    sys.modules['evdev'] = MagicMock()
    sys.modules['evdev.eventio'] = MagicMock()

# Add the project root to the import path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))

import pytest
from PyQt6.QtCore import QCoreApplication, QEvent
from PyQt6.QtWidgets import QApplication


@pytest.fixture(scope="session", autouse=True)
def bundled_fontawesome5(qapp):
    from infrastructure.common.qt.icons import install_bundled_fontawesome5
    install_bundled_fontawesome5()


@pytest.fixture(scope="session", autouse=True)
def delete_leftover_windows_before_pyqt_exits(qapp):
    yield
    for window in QApplication.topLevelWidgets():
        window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)


@pytest.fixture(scope="module", autouse=True)
def collect_garbage_between_modules_never_amid_a_paint():
    gc.disable()
    yield
    gc.collect()
    gc.enable()


@pytest.fixture(autouse=True)
def silence_sounds():
    """Mutes sound playback (SoundFeedback) in all tests."""
    with patch("infrastructure.common.audio.feedback.SoundFeedback.play"):
        yield


@pytest.fixture
def mock_gamepad(qapp):
    """
    GamepadWatcher without starting the _loop thread.

    Patches threading.Thread before __init__ calls it,
    so the evdev loop never starts — tests are fully isolated
    from hardware and UInput permissions.
    """
    with patch("infrastructure.linux.input.gamepad_watcher.threading.Thread"):
        from infrastructure.linux.input.gamepad_watcher import GamepadWatcher
        gw = GamepadWatcher()
    return gw


@pytest.fixture
def connected_gamepad(mock_gamepad):
    mock_gamepad._on_connected_hop()
    return mock_gamepad
