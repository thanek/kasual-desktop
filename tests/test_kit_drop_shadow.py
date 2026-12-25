"""The drop shadow keeps its shape at the screen scales Kasual Desktop asks Qt for."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

_LIB = Path(__file__).resolve().parent.parent / "lib"

_PRINT_THE_SHADES_OF_A_SHADOWED_CARD = """
from PyQt6.QtCore import QCoreApplication, QEvent
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication, QWidget
from kasual_kit.drop_shadow import DropShadow

app = QApplication([])
board = QWidget()
board.resize(400, 400)
board.setStyleSheet("background: white;")
card = QWidget(board)
card.setGeometry(80, 80, 240, 240)
card.setStyleSheet("background: rgba(0, 0, 255, 120);")
shadow = DropShadow(card)
shadow.setOffset(0, 8)
shadow.setBlurRadius(12)
shadow.setColor(QColor(0, 0, 0, 200))
card.setGraphicsEffect(shadow)
board.show()
picture = board.grab().toImage()
ratio = picture.devicePixelRatio()
for x, y in ((104, 104), (296, 104), (104, 296), (296, 296), (200, 326), (20, 20)):
    print(*picture.pixelColor(round(x * ratio), round(y * ratio)).getRgb()[:3])
board.deleteLater()
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
"""


def _shades_at(scale):
    environment = os.environ | {"QT_QPA_PLATFORM": "offscreen", "QT_SCALE_FACTOR": str(scale),
                                "PYTHONPATH": str(_LIB)}
    printed = subprocess.run([sys.executable, "-c", _PRINT_THE_SHADES_OF_A_SHADOWED_CARD],
                             env=environment, capture_output=True, text=True, check=True).stdout
    return [tuple(map(int, line.split())) for line in printed.splitlines()]


@pytest.mark.parametrize("scale", [0.6, 0.75, 1, 1.33, 2])
def test_a_see_through_card_is_shaded_evenly_and_casts_a_shadow_below(scale):
    *inside, below, far_away = _shades_at(scale)
    for shade in inside:
        assert shade == pytest.approx(inside[0], abs=4)
    assert max(below) < 230
    assert far_away == (255, 255, 255)
