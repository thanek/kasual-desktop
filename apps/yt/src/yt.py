import os
import sys
from collections.abc import MutableMapping
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))

from PyQt6.QtWidgets import QApplication, QMainWindow
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtCore import QUrl
from PyQt6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage, QWebEngineScript

from adblocker import AdBlocker, JS_PATCH
from kasual_kit.key_presses import Key, press
from kasual_kit.navigation import Event
from kasual_kit.navigation_feed import NavigationFeed
from kasual_kit.pad_source import pad_source_for
from kasual_kit.screen import show_fullscreen_where_kasual_is

APP_ID = "kasual-youtube"
_QT_SCALE = "QT_SCALE_FACTOR"

_KEYS = {
    Event.SELECT: Key.ENTER,
    Event.CANCEL: Key.ESCAPE,
    Event.LEFT:   Key.LEFT,
    Event.RIGHT:  Key.RIGHT,
    Event.UP:     Key.UP,
    Event.DOWN:   Key.DOWN,
}


def keep_webengine_from_cutting_the_page_off(environment: MutableMapping[str, str]) -> None:
    if float(environment.get(_QT_SCALE, 1)) < 1:
        del environment[_QT_SCALE]


def drive_with_the_pad(window: QMainWindow) -> None:
    source = pad_source_for(APP_ID, window)
    navigation = NavigationFeed(source, parent=window)
    navigation.on_event(lambda event: _press_the_key_for(event, window))
    source.start()


def _press_the_key_for(event: Event, window: QMainWindow) -> None:
    key = _KEYS.get(event)
    if key is not None:
        press(key, window)


# ── Entrypoint ─────────────────────────────────────────────────────────────

def main() -> None:
    keep_webengine_from_cutting_the_page_off(os.environ)
    app = QApplication(sys.argv)
    # Wayland takes the window's app_id from here; without it the window reports
    # "python3" and Kasual Desktop cannot tell its own app from a foreign one.
    app.setDesktopFileName(APP_ID)
    window = QMainWindow()
    window.setWindowTitle("YouTube")

    profile = QWebEngineProfile("youtube-tv", app)
    profile.setHttpUserAgent(
        "Mozilla/5.0 (SMART-TV; Linux; Tizen 6.0) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Version/6.0 TV Safari/537.36"
    )
    profile.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
    )

    profile.setUrlRequestInterceptor(
        AdBlocker()
    )
    script = QWebEngineScript()
    script.setName("yt-adblock")
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(True)
    script.setSourceCode(JS_PATCH)
    profile.scripts().insert(script)

    page = QWebEnginePage(profile, None)
    view = QWebEngineView()
    view.setPage(page)
    view.setUrl(QUrl("https://www.youtube.com/tv#"))
    window.setCentralWidget(view)
    show_fullscreen_where_kasual_is(window)
    view.setFocus()

    drive_with_the_pad(window)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
