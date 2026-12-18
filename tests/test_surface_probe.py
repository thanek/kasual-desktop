import json

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.surface_probe import PROBE_COLOR, SurfaceProbe


def _surface(qapp, width=120, height=80):
    surface = QWidget()
    surface.resize(width, height)
    surface.show()
    qapp.processEvents()
    return surface


def _painted(surface) -> QImage:
    return surface.grab().toImage()


class TestSurfaceProbe:
    def test_a_shown_surface_is_flooded_edge_to_edge(self, qapp):
        surface = _surface(qapp)
        probe = SurfaceProbe()
        probe.flood()
        image = _painted(surface)
        corners = [(0, 0), (image.width() - 1, 0), (0, image.height() - 1),
                   (image.width() - 1, image.height() - 1)]
        assert all(QColor(image.pixel(x, y)) == PROBE_COLOR for x, y in corners)
        probe.recede()
        surface.close()

    def test_what_a_translucent_surface_leaves_clear_stays_clear(self, qapp):
        surface = QWidget()
        surface.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        surface.resize(120, 80)
        pill = QWidget(surface)
        pill.setGeometry(40, 20, 40, 40)
        pill.setAutoFillBackground(True)
        surface.show()
        qapp.processEvents()
        probe = SurfaceProbe()
        probe.flood()
        image = _painted(surface)
        probe.recede()
        surface.close()
        assert QColor.fromRgba(image.pixel(60, 40)) == PROBE_COLOR
        assert QColor.fromRgba(image.pixel(5, 5)).alpha() == 0

    def test_receding_gives_the_surface_back(self, qapp):
        surface = _surface(qapp)
        probe = SurfaceProbe()
        probe.flood()
        probe.recede()
        qapp.processEvents()
        assert QColor(_painted(surface).pixel(1, 1)) != PROBE_COLOR
        surface.close()

    def test_hidden_surfaces_are_left_alone(self, qapp):
        hidden = QWidget()
        probe = SurfaceProbe()
        probe.flood()
        assert hidden.findChildren(QWidget) == []
        probe.recede()

    def test_the_answer_names_the_colour_and_the_screen(self, qapp):
        surface = _surface(qapp)
        probe = SurfaceProbe()
        answer = json.loads(json.dumps(probe.flood()))
        probe.recede()
        surface.close()
        assert answer['color'] == PROBE_COLOR.name()
        assert len(answer['screen']) == 4 and answer['screen'][2] > 0
