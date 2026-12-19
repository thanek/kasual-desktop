import os

from PyQt6.QtWidgets import QApplication, QWidget

KASUAL_SCREEN_ENV = "KD_SCREEN"


def kasual_screen_name() -> str | None:
    return os.environ.get(KASUAL_SCREEN_ENV) or None


def show_fullscreen_where_kasual_is(window: QWidget) -> None:
    named = kasual_screen_name()
    screen = next((s for s in QApplication.screens() if s.name() == named), None)
    if screen is not None:
        window.winId()
        window.windowHandle().setScreen(screen)
    window.showFullScreen()
