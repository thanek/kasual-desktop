"""Tests for holding a curtain over the screen across a restart on Windows."""

import os
import sys
from pathlib import Path

import pytest
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QWidget

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows named pipes")

from infrastructure.common.qt.ui.curtain_window import StillFrame  # noqa: E402
from infrastructure.windows.restart_curtain import RestartCurtain  # noqa: E402

HELD = "KD_RESTART_CURTAIN"
SOURCES = Path(__file__).parents[1]
LIFTABLE_CURTAIN = f'''
import sys
from pathlib import Path
sys.path[:0] = [{str(SOURCES / "src")!r}, {str(SOURCES / "lib")!r}]
from PyQt6.QtCore import QCoreApplication, QTimer
from infrastructure.windows.restart_curtain import CurtainPipe
app = QCoreApplication([])
def lift():
    Path(__file__).with_name("lifted").touch()
    app.quit()
pipe = CurtainPipe(sys.argv[2], lift, parent=app)
pipe.announce_the_curtain_is_up()
QTimer.singleShot(10000, app.quit)
app.exec()
'''
CRASHING_CURTAIN = "raise SystemExit(1)\n"


def _draw(tmp_path, script, still_frame):
    entry, environment = tmp_path / "curtain.py", dict(os.environ)
    entry.write_text(script, encoding="utf-8")
    curtain = RestartCurtain(entry, environment=environment, picture_folder=tmp_path)
    curtain.draw_from(still_frame)
    curtain.draw()
    return environment


def _still_frame():
    picture = QPixmap(4, 4)
    picture.fill()
    return StillFrame(picture, "HDMI-1")


def test_draws_nothing_while_kasual_desktop_is_out_of_sight(qapp, tmp_path):
    assert HELD not in _draw(tmp_path, LIFTABLE_CURTAIN, lambda: None)


def test_a_curtain_that_fails_does_not_hold_the_restart_up(qapp, tmp_path):
    assert HELD not in _draw(tmp_path, CRASHING_CURTAIN, _still_frame)


def test_the_successor_lifts_the_curtain_it_inherited(qapp, qtbot, tmp_path):
    environment = _draw(tmp_path, LIFTABLE_CURTAIN, _still_frame)
    assert HELD in environment
    successor = RestartCurtain(Path("unused"), environment=environment)
    assert HELD not in environment
    successor.lift_once_drawn(QWidget())
    qtbot.waitUntil((tmp_path / "lifted").exists, timeout=5000)
