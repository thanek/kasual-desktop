"""Whether the screen shows Kasual Desktop alone: its surfaces flooded with one colour, any other colour in a capture is something else on top or a gap beneath."""

import os
import time
from collections import deque

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QImage

from tests.behavioral.harness.kd_client import KDClient
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.screen_capture import Capture

_CELL_PX = 4
_TOLERANCE = 40
_FLOOD_SETTLE_S = 0.6
_REGIONS_LISTED = 6
_ATTEMPTS = 3
_IMAGE_WAIT_S = 5.0
_IMAGE_POLL_S = 0.1


def _cells_off_colour(image: QImage, color: QColor) -> tuple[set[tuple[int, int]], int, int]:
    columns, rows = max(1, image.width() // _CELL_PX), max(1, image.height() // _CELL_PX)
    cells = image.scaled(columns, rows, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    cells = cells.convertToFormat(QImage.Format.Format_RGB888)
    data, stride = bytes(cells.constBits().asstring(cells.sizeInBytes())), cells.bytesPerLine()
    expected = (color.red(), color.green(), color.blue())
    off = set()
    for row in range(rows):
        line = row * stride
        for column in range(columns):
            pixel = data[line + 3 * column: line + 3 * column + 3]
            if any(abs(have - want) > _TOLERANCE for have, want in zip(pixel, expected)):
                off.add((column, row))
    return off, columns, rows


def _regions(off: set[tuple[int, int]]) -> list[QRect]:
    regions, unseen = [], set(off)
    while unseen:
        first = unseen.pop()
        left = right = first[0]
        top = bottom = first[1]
        queue = deque([first])
        while queue:
            column, row = queue.popleft()
            left, right = min(left, column), max(right, column)
            top, bottom = min(top, row), max(bottom, row)
            for neighbour in ((column + 1, row), (column - 1, row),
                              (column, row + 1), (column, row - 1)):
                if neighbour in unseen:
                    unseen.remove(neighbour)
                    queue.append(neighbour)
        regions.append(QRect(left * _CELL_PX, top * _CELL_PX,
                             (right - left + 1) * _CELL_PX, (bottom - top + 1) * _CELL_PX))
    return sorted(regions, key=lambda r: r.width() * r.height(), reverse=True)


def _image_once_written(path: str) -> QImage:
    deadline = time.monotonic() + _IMAGE_WAIT_S
    image = QImage(path)
    while image.isNull() and time.monotonic() < deadline:
        time.sleep(_IMAGE_POLL_S)
        image = QImage(path)
    return image


def _kd_screen(capture: QImage, screen: list[int]) -> QImage:
    rect = QRect(*screen)
    return capture.copy(rect) if capture.rect().contains(rect) else capture


def _described(regions: list[QRect]) -> str:
    listed = ', '.join(f'{r.width()}×{r.height()} at {r.x()},{r.y()}'
                       for r in regions[:_REGIONS_LISTED])
    more = len(regions) - _REGIONS_LISTED
    return listed + (f' and {more} more' if more > 0 else '')


class ScreenProbe:
    def __init__(self, kd: KDClient, capture: Capture, artifacts: str) -> None:
        self._kd = kd
        self._capture = capture
        self._artifacts = artifacts
        self.history: list[dict] = []

    def recede(self) -> None:
        self._kd.flood_surfaces(False)

    def expect_kd_alone(self, where: str) -> None:
        what = f'the screen shows Kasual Desktop alone {where}'
        regions, path, flood = self._foreign_regions(where)
        self.history.append({'at': time.time(), 'where': where, 'flood': flood,
                             'foreign': [[r.x(), r.y(), r.width(), r.height()] for r in regions]})
        if not regions:
            os.remove(path)
            report(what, 'PASS', 'every pixel of its screen is one of its surfaces')
            return
        report(what, 'FAIL', f'not Kasual Desktop: {_described(regions)} — the capture with '
                             f'its surfaces flooded {flood["color"]} is {path}')

    def _foreign_regions(self, where: str) -> tuple[list[QRect], str, dict]:
        os.makedirs(self._artifacts, exist_ok=True)
        path = os.path.join(self._artifacts, f'screen-probe-{time.strftime("%Y%m%d-%H%M%S")}-'
                                             f'{where.replace(" ", "_")}.png')
        flood = self._kd.flood_surfaces(True)
        try:
            regions = []
            for _ in range(_ATTEMPTS):
                time.sleep(_FLOOD_SETTLE_S)
                regions = self._regions_in_a_capture(path, flood)
                if not regions:
                    break
            return regions, path, flood
        finally:
            self.recede()

    def _regions_in_a_capture(self, path: str, flood: dict) -> list[QRect]:
        if os.path.exists(path):
            os.remove(path)
        try:
            self._capture(path)
        except Exception as exc:
            report('screen captured', 'FAIL', str(exc))
            raise ScenarioAborted('the screen could not be captured') from exc
        image = _image_once_written(path)
        if image.isNull():
            report('screen captured', 'FAIL', f'no image in {path}')
            raise ScenarioAborted('the screen capture is empty')
        off, _, _ = _cells_off_colour(_kd_screen(image, flood['screen']), QColor(flood['color']))
        return _regions(off)
