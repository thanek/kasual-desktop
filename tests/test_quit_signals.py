"""Tests for quitting on signals, on a process of its own: the handlers are process-wide."""

import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux-only")

_SRC = Path(__file__).parent.parent / "src"
_KILLED_AFTER_S = 15

_APP = """
from PyQt6.QtCore import QCoreApplication, QTimer
from infrastructure.linux.quit_signals import QuitOnSignals
app = QCoreApplication([])
QuitOnSignals(app)
app.aboutToQuit.connect(lambda: print("cleaned up", flush=True))
"""
_RUN = _APP + """
QTimer.singleShot(0, lambda: print("running", flush=True))
app.exec()
"""
_HANG = _APP + """
import time
print("running", flush=True)
while True:
    time.sleep(0.05)
"""


def _started(code):
    process = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True,
                               env={**os.environ, "PYTHONPATH": str(_SRC)})
    assert process.stdout.readline() == "running\n"
    return process


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_a_signal_cleans_up_and_quits(number):
    process = _started(_RUN)
    process.send_signal(number)
    output, _ = process.communicate(timeout=_KILLED_AFTER_S)
    assert output == "cleaned up\n"
    assert process.returncode == 0


def test_a_second_signal_kills_an_app_that_does_not_quit():
    process = _started(_HANG)
    try:
        process.send_signal(signal.SIGINT)
        with pytest.raises(subprocess.TimeoutExpired):
            process.wait(timeout=0.5)
        process.send_signal(signal.SIGINT)
        assert process.wait(timeout=_KILLED_AFTER_S) == -signal.SIGINT
    finally:
        process.kill()
        process.communicate()
