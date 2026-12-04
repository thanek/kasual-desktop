#!/usr/bin/env python3
import ctypes
import json
import os
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

TITLE = "Kasual Glass Spike"
LAYER_NAMESPACE = "window"
CORNER_RADIUS = 40
STEP_PX = 40
LIFETIME_MS = 180_000
CLI_TIMEOUT_S = 3
COMMIT_AFTER_MS = 100


def desktop() -> str:
    return os.environ.get("XDG_CURRENT_DESKTOP", "").lower()


def on_gnome() -> bool:
    return "gnome" in desktop()


def wants_layer_shell() -> bool:
    return os.environ.get("WAYLAND_DISPLAY") is not None and not on_gnome()


if wants_layer_shell():
    os.environ["QT_WAYLAND_SHELL_INTEGRATION"] = "layer-shell"

from PyQt6 import sip
from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtDBus import QDBusConnection, QDBusInterface
from PyQt6.QtGui import (
    QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPen,
    QRadialGradient, QRegion,
)
from PyQt6.QtWidgets import QApplication, QWidget


@dataclass
class Look:
    blur: float = 6
    refraction: float = 40
    bevel: float = 48
    dispersion: float = 1.5
    saturation: float = 1.3
    tint: float = 0.6

    def tuned(self, field: str, delta: float) -> None:
        setattr(self, field, round(max(0.0, getattr(self, field) + delta), 2))

    def __str__(self) -> str:
        return " · ".join(f"{name} {value:g} ({keys})" for (name, value), keys
                          in zip(asdict(self).items(), TUNING_KEYS))


TUNING_KEYS = ("Q/A", "W/S", "E/D", "R/F", "T/G", "Y/H")
TUNING = {
    Qt.Key.Key_Q: ("blur", 2), Qt.Key.Key_A: ("blur", -2),
    Qt.Key.Key_W: ("refraction", 4), Qt.Key.Key_S: ("refraction", -4),
    Qt.Key.Key_E: ("bevel", 4), Qt.Key.Key_D: ("bevel", -4),
    Qt.Key.Key_R: ("dispersion", 0.5), Qt.Key.Key_F: ("dispersion", -0.5),
    Qt.Key.Key_T: ("saturation", 0.1), Qt.Key.Key_G: ("saturation", -0.1),
    Qt.Key.Key_Y: ("tint", 0.1), Qt.Key.Key_H: ("tint", -0.1),
}


def run(*argv: str) -> str:
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=CLI_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"failed: {exc}"
    return (done.stdout + done.stderr).strip() or f"rc={done.returncode}"


def report(backend: str, message: str) -> None:
    print(f"[glass:{backend}] {message}", flush=True)


def rounded(rect: QRectF) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, CORNER_RADIUS, CORNER_RADIUS)
    return path


class GnomeBlur:
    name = "gnome"

    def __init__(self) -> None:
        self._service = QDBusInterface(
            "org.consoledesktop.GlassSpike", "/org/consoledesktop/GlassSpike",
            "org.consoledesktop.GlassSpike", QDBusConnection.sessionBus())

    def enable(self, window: QWidget, cards: list[QRectF], look: "Look") -> None:
        self._send([{"x": c.x(), "y": c.y(), "w": c.width(), "h": c.height(),
                     "r": CORNER_RADIUS} for c in cards], asdict(look))

    def disable(self, window: QWidget) -> None:
        self._send([], {})

    def _send(self, panes: list[dict], look: dict) -> None:
        reply = self._service.call("SetGlass", TITLE, json.dumps({"panes": panes, "look": look}))
        report(self.name, reply.errorMessage() or str(reply.arguments()))


class KWinBlur:
    name = "kde"
    _LIBRARY = "libKF6WindowSystem.so.6"
    _ENABLE_BLUR_BEHIND = "_ZN14KWindowEffects16enableBlurBehindEP7QWindowbRK7QRegion"

    def __init__(self) -> None:
        self._enable_blur_behind = getattr(ctypes.CDLL(self._LIBRARY), self._ENABLE_BLUR_BEHIND)
        self._enable_blur_behind.restype = None
        self._enable_blur_behind.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_void_p]

    def enable(self, window: QWidget, cards: list[QRectF], look: "Look") -> None:
        region = QRegion()
        for card in cards:
            region = region.united(QRegion(rounded(card).toFillPolygon().toPolygon()))
        self._call(window, True, region)
        report(self.name, f"blur behind {len(cards)} cards")

    def disable(self, window: QWidget) -> None:
        self._call(window, False, QRegion())
        report(self.name, "blur off")

    def _call(self, window: QWidget, enabled: bool, region: QRegion) -> None:
        self._enable_blur_behind(sip.unwrapinstance(window.windowHandle()), enabled,
                                 sip.unwrapinstance(region))
        QTimer.singleShot(COMMIT_AFTER_MS, lambda: window.repaint())


class HyprlandBlur:
    name = "hyprland"
    _LUA_RULE = (f'hl.layer_rule({{ name = "kasual-glass-spike", '
                 f'match = {{ namespace = "^{LAYER_NAMESPACE}$" }}, '
                 f'blur = true, ignore_alpha = 0.01 }})')
    _KEYWORD_RULES = (
        f"blur on, ignore_alpha 0.01, match:namespace ^{LAYER_NAMESPACE}$",
        f"blur, {LAYER_NAMESPACE}",
        f"ignorealpha 0.01, {LAYER_NAMESPACE}",
    )

    def __init__(self) -> None:
        self._enabled = False

    def enable(self, window: QWidget, cards: list[QRectF], look: "Look") -> None:
        if self._enabled:
            return
        self._enabled = True
        report(self.name, f"version: {run('hyprctl', 'version').splitlines()[0]}")
        report(self.name, f"lua  {self._LUA_RULE} -> {run('hyprctl', 'eval', self._LUA_RULE)}")
        for rule in self._KEYWORD_RULES:
            report(self.name, f"conf layerrule {rule} -> {run('hyprctl', 'keyword', 'layerrule', rule)}")
        report(self.name, f"layers: {run('hyprctl', 'layers')}")

    def disable(self, window: QWidget) -> None:
        self._enabled = False
        report(self.name, f"reload -> {run('hyprctl', 'reload')}")


class SwayBlur:
    name = "sway"
    _EFFECTS = ("blur enable", "blur_ignore_transparent enable", "corner_radius 0")

    def enable(self, window: QWidget, cards: list[QRectF], look: "Look") -> None:
        report(self.name, f"version: {run('swaymsg', '-t', 'get_version')}")
        for effect in self._EFFECTS:
            report(self.name, f"layer_effects {effect} -> "
                              f"{run('swaymsg', 'layer_effects', LAYER_NAMESPACE, effect)}")

    def disable(self, window: QWidget) -> None:
        report(self.name, f"reset -> {run('swaymsg', 'layer_effects', LAYER_NAMESPACE, 'reset')}")


class NoBlur:
    name = "none"

    def enable(self, window: QWidget, cards: list[QRectF], look: "Look") -> None:
        report(self.name, f"no blur backend for '{desktop()}'")

    def disable(self, window: QWidget) -> None:
        pass


def blur_backend():
    if on_gnome():
        return GnomeBlur()
    if "kde" in desktop():
        return KWinBlur()
    if "hyprland" in desktop() and shutil.which("hyprctl"):
        return HyprlandBlur()
    if "sway" in desktop() and shutil.which("swaymsg"):
        return SwayBlur()
    return NoBlur()


def white(alpha: float) -> QColor:
    return QColor(255, 255, 255, max(0, min(255, round(alpha))))


def paint_glass(painter: QPainter, card: QRectF, title: str, focused: bool, tint: float) -> None:
    path = rounded(card)

    body = QLinearGradient(card.topLeft(), card.bottomLeft())
    body.setColorAt(0.0, white(56 * tint))
    body.setColorAt(1.0, white(18 * tint))
    painter.fillPath(path, body)

    sheen = QRadialGradient(card.topLeft() + QPointF(card.width() * 0.2, 0), card.width() * 0.7)
    sheen.setColorAt(0.0, white(60 * tint))
    sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.fillPath(path, sheen)

    rim = QLinearGradient(card.topLeft(), card.bottomRight())
    rim.setColorAt(0.0, QColor(255, 255, 255, 230 if focused else 170))
    rim.setColorAt(0.5, QColor(255, 255, 255, 30))
    rim.setColorAt(1.0, QColor(255, 255, 255, 140 if focused else 90))
    painter.setPen(QPen(rim, 3.0 if focused else 1.5))
    painter.drawPath(rounded(card.adjusted(0.75, 0.75, -0.75, -0.75)))

    painter.setPen(QColor(0, 0, 0, 90))
    painter.setFont(QFont("Sans", 28, QFont.Weight.DemiBold))
    painter.drawText(card.translated(1, 2), Qt.AlignmentFlag.AlignCenter, title)
    painter.setPen(QColor("white"))
    painter.drawText(card, Qt.AlignmentFlag.AlignCenter, title)


class GlassWindow(QWidget):
    _TITLES = ("Kasual Desktop", "Steam", "Netflix")
    _HINT = "Arrows: move · Tab: next card · B: blur on/off · Esc: quit"

    def __init__(self, blur) -> None:
        super().__init__()
        self._blur = blur
        self._blurred = True
        self._look = Look()
        self._focus = 0
        self._cards: list[QRectF] = []
        self.setWindowTitle(TITLE)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        QTimer.singleShot(LIFETIME_MS, self.close)

    def present(self) -> None:
        if wants_layer_shell():
            self._become_layer_surface()
            self.show()
        else:
            self.setGeometry(QGuiApplication.primaryScreen().geometry())
            self.show()

    def _become_layer_surface(self) -> None:
        from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer
        from infrastructure.linux.wayland.layer_shell import make_layer_surface
        promoted = make_layer_surface(self, layer=Layer.OVERLAY, anchors=Anchor.ALL,
                                      exclusive_zone=-1, keyboard=Keyboard.EXCLUSIVE)
        report("layer-shell", "overlay surface" if promoted else "NOT a layer surface")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(300, self._lay_out_cards)

    def _lay_out_cards(self) -> None:
        w, h = self.width(), self.height()
        self._cards = [
            QRectF(w / 2 - 360, h / 2 - 210, 720, 420),
            QRectF(w / 2 - 760, h / 2 - 100, 320, 200),
            QRectF(w / 2 + 440, h / 2 - 100, 320, 200),
        ]
        self._sync_blur()
        self.update()

    def _sync_blur(self) -> None:
        if self._blurred:
            self._blur.enable(self, self._cards, self._look)
        else:
            self._blur.disable(self)

    def keyPressEvent(self, event) -> None:
        key = event.key()
        moves = {
            Qt.Key.Key_Left: (-STEP_PX, 0), Qt.Key.Key_Right: (STEP_PX, 0),
            Qt.Key.Key_Up: (0, -STEP_PX), Qt.Key.Key_Down: (0, STEP_PX),
        }
        if key == Qt.Key.Key_Escape:
            self.close()
        elif key == Qt.Key.Key_Tab:
            self._focus = (self._focus + 1) % len(self._cards)
        elif key == Qt.Key.Key_B:
            self._blurred = not self._blurred
            self._sync_blur()
        elif key in TUNING:
            self._look.tuned(*TUNING[key])
            report("look", str(self._look))
            self._sync_blur()
        elif key in moves and self._cards:
            self._cards[self._focus].translate(*moves[key])
            self._sync_blur()
        self.update()

    def closeEvent(self, event) -> None:
        self._blur.disable(self)
        super().closeEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for index, (card, title) in enumerate(zip(self._cards, self._TITLES)):
            paint_glass(painter, card, title, focused=index == self._focus, tint=self._look.tint)
        painter.setPen(QColor("white"))
        painter.setFont(QFont("Sans", 14))
        painter.drawText(self.rect().adjusted(0, 0, 0, -40),
                         Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                         f"{self._HINT}   [{self._blur.name}, blur {'on' if self._blurred else 'off'}]\n{self._look}")


def main() -> int:
    app = QApplication(sys.argv)
    report("platform", f"{QGuiApplication.platformName()} on '{desktop()}'")
    window = GlassWindow(blur_backend())
    window.present()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
