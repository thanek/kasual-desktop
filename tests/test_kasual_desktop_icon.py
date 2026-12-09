from PyQt6.QtGui import QIcon

from infrastructure.common.qt import brand_icon


def test_bundled_renderings_stand_in_when_the_theme_lacks_the_icon(qapp, monkeypatch):
    monkeypatch.setattr(QIcon, "fromTheme", staticmethod(lambda name, fallback: fallback))

    icon = brand_icon.kasual_desktop_icon()

    assert {size.width() for size in icon.availableSizes()} == {16, 22, 24, 32, 48, 64, 128, 256, 512}


def test_theme_icon_wins_over_bundled_renderings(qapp, monkeypatch):
    themed = QIcon.fromTheme("input-gaming")
    monkeypatch.setattr(QIcon, "fromTheme", staticmethod(lambda name, fallback: themed if name == "kasual-desktop" else fallback))

    assert brand_icon.kasual_desktop_icon() is themed
