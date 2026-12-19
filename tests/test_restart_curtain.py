"""Tests for holding a curtain over the screen across a restart in place."""

import sys
import time
from pathlib import Path

import pytest
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QWidget

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="exec restart")

from infrastructure.linux.restart_curtain import (  # noqa: E402
    RestartCurtain, StillFrame, curtain_fd_held_in,
)

ANNOUNCING_CURTAIN = 'import sys\nprint("shown", flush=True)\nsys.stdin.read()\n'
SCREEN_REPORTING_CURTAIN = (
    'import os, sys\nopen(sys.argv[1] + ".screen", "w").write(os.environ["KD_SCREEN"])\n'
    'print("shown", flush=True)\nsys.stdin.read()\n')
SILENT_CURTAIN = 'import sys\nsys.stdin.read()\n'


def _curtain(tmp_path, script, environment, frame=True, shown_within_s=2.0):
    entry = tmp_path / "curtain.py"
    entry.write_text(script)
    curtain = RestartCurtain(entry, environment=environment, shown_within_s=shown_within_s,
                             picture_folder=lambda: tmp_path)
    if frame:
        picture = QPixmap(4, 4)
        curtain.draw_from(lambda: StillFrame(picture, "HDMI-1"))
    return curtain


def _held_pid(environment):
    return int(environment["KD_RESTART_CURTAIN"].partition(":")[2])


def _gone_within(pid, seconds=3.0):
    deadline = time.monotonic() + seconds
    while Path(f"/proc/{pid}").exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    return not Path(f"/proc/{pid}").exists()


def test_draws_nothing_while_kasual_desktop_is_out_of_sight(qapp, tmp_path):
    environment = {}
    _curtain(tmp_path, ANNOUNCING_CURTAIN, environment, frame=False).draw()
    assert environment == {}


def test_a_curtain_on_the_screen_is_handed_to_the_restarted_kasual_desktop(qapp, tmp_path):
    environment = {}
    _curtain(tmp_path, ANNOUNCING_CURTAIN, environment).draw()
    pid = _held_pid(environment)
    restarted = RestartCurtain(Path("unused"), environment=environment)
    assert "KD_RESTART_CURTAIN" not in environment
    restarted.lift_once_drawn(QWidget())
    assert _gone_within(pid)


def test_the_curtain_is_told_kasual_desktops_screen_as_apps_are(qapp, tmp_path):
    environment = {}
    _curtain(tmp_path, SCREEN_REPORTING_CURTAIN, environment).draw()
    pid = _held_pid(environment)
    RestartCurtain(Path("unused"), environment=environment).lift_once_drawn(QWidget())
    assert _gone_within(pid)
    assert (tmp_path / "kasual-desktop-restart-curtain.png.screen").read_text() == "HDMI-1"


def test_a_curtain_late_on_the_screen_is_let_go_at_once(qapp, tmp_path):
    environment = {}
    _curtain(tmp_path, SILENT_CURTAIN, environment, shown_within_s=0.2).draw()
    assert environment == {}


def test_the_held_curtain_names_the_end_to_keep_open():
    assert curtain_fd_held_in({"KD_RESTART_CURTAIN": "7:1234"}) == 7


def test_a_garbled_curtain_is_ignored():
    environment = {"KD_RESTART_CURTAIN": "seven"}
    assert curtain_fd_held_in(environment) is None
    RestartCurtain(Path("unused"), environment=environment).lift_once_drawn(QWidget())
