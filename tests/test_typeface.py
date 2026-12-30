"""Tests for wearing the chosen typeface across the widgets already shown."""

import pytest
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from domain.appearance.font import INTER, OUTFIT, SYSTEM_FONT
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.typeface import Typeface, worn_folder
from kasual_kit.typeface import TYPEFACE_FOLDER_ENV, wear_the_typeface_of_kasual_desktop


@pytest.fixture
def typeface(qapp):
    system = QFont(qapp.font())
    yield Typeface(qapp)
    qapp.setFont(system)


@pytest.fixture
def labels(qapp):
    window = QWidget()
    plain, sized = QLabel("plain"), QLabel("sized")
    sized.setStyleSheet(styles.label(18))
    layout = QVBoxLayout(window)
    layout.addWidget(plain)
    layout.addWidget(sized)
    window.show()
    qapp.processEvents()
    yield plain, sized
    window.deleteLater()


def _families(widgets):
    return [widget.font().family() for widget in widgets]


def _wear(qapp, typeface, *fonts):
    for font in fonts:
        typeface.wear(font)
    qapp.processEvents()


def test_a_shown_widget_takes_the_chosen_font(qapp, typeface, labels):
    _wear(qapp, typeface, OUTFIT)
    assert _families(labels) == ["Outfit", "Outfit"]


def test_a_style_sheet_keeps_its_size_with_the_new_font(qapp, typeface, labels):
    _plain, sized = labels
    size = sized.font().pixelSize()
    _wear(qapp, typeface, INTER)
    assert (sized.font().family(), sized.font().pixelSize()) == ("Inter", size)


def test_the_system_font_comes_back(qapp, typeface, labels):
    system = qapp.font().family()
    _wear(qapp, typeface, OUTFIT, SYSTEM_FONT)
    assert _families(labels) == [system, system]


def test_an_app_writes_with_the_same_font(qapp, typeface, monkeypatch):
    typeface.wear(OUTFIT)
    monkeypatch.setenv(TYPEFACE_FOLDER_ENV, str(worn_folder()))
    typeface.wear(SYSTEM_FONT)
    wear_the_typeface_of_kasual_desktop(qapp)
    assert qapp.font().family() == "Outfit"


def test_the_system_font_leaves_no_folder_to_tell_apps_about(qapp, typeface):
    _wear(qapp, typeface, OUTFIT, SYSTEM_FONT)
    assert worn_folder() is None
