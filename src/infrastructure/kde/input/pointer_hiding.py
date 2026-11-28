import logging
import subprocess
from typing import Protocol

from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

from domain.input.pointer_hiding import PointerHiding

logger = logging.getLogger(__name__)

_KWIN_SVC = "org.kde.KWin"
_EFFECTS_PATH = "/Effects"
_EFFECTS_IFACE = "org.kde.kwin.Effects"
HIDE_CURSOR_EFFECT = "hidecursor"

EFFECT_GROUP = "Effect-hidecursor"
INACTIVITY_DURATION = "InactivityDuration"
SET_BY_KASUAL_DESKTOP = "InactivityDurationSetByKasualDesktop"
PLUGINS_GROUP = "Plugins"
ENABLED_BY_USER = f"{HIDE_CURSOR_EFFECT}Enabled"
IDLE_SECONDS = "1"


class Effects(Protocol):
    def call(self, method: str, *args) -> QDBusMessage: ...


class KwinRc(Protocol):
    def read(self, group: str, key: str) -> str: ...
    def write(self, group: str, key: str, value: str) -> None: ...
    def delete(self, group: str, key: str) -> None: ...


class KconfigKwinRc(KwinRc):
    def read(self, group: str, key: str) -> str:
        return self._run("kreadconfig6", group, key).stdout.strip()

    def write(self, group: str, key: str, value: str) -> None:
        self._run("kwriteconfig6", group, key, value)

    def delete(self, group: str, key: str) -> None:
        self._run("kwriteconfig6", group, key, "--delete")

    @staticmethod
    def _run(tool: str, group: str, key: str, *rest: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [tool, "--file", "kwinrc", "--group", group, "--key", key, *rest],
            capture_output=True, text=True)


def _answer(reply: QDBusMessage) -> bool:
    return reply.type() == QDBusMessage.MessageType.ReplyMessage and bool(reply.arguments()[0])


def _kwin_effects() -> Effects:
    return QDBusInterface(_KWIN_SVC, _EFFECTS_PATH, _EFFECTS_IFACE, QDBusConnection.sessionBus())


class KwinPointerHiding(PointerHiding):
    def __init__(self, effects: Effects | None = None, kwinrc: KwinRc | None = None) -> None:
        self._effects = effects or _kwin_effects()
        self._kwinrc = kwinrc or KconfigKwinRc()
        self._hiding = False
        self._loaded_by_us = False
        self._clean_up_after_a_crash()

    def hide_while_idle(self) -> None:
        if self._hiding:
            return
        self._hiding = True
        self._claim_inactivity_duration()
        if not self._loaded():
            self._loaded_by_us = self._load()
        self._reconfigure()
        if self._loaded_by_us:
            logger.info("KWin: the idle pointer hides (%s loaded)", HIDE_CURSOR_EFFECT)
        elif not self._loaded():
            logger.warning("KWin: cannot load the %s effect; the idle pointer stays on screen",
                           HIDE_CURSOR_EFFECT)

    def keep_visible(self) -> None:
        if not self._hiding:
            return
        self._hiding = False
        self._release_inactivity_duration()
        if self._loaded_by_us:
            self._unload()
            self._loaded_by_us = False
        else:
            self._reconfigure()

    def _clean_up_after_a_crash(self) -> None:
        if not self._kwinrc.read(EFFECT_GROUP, SET_BY_KASUAL_DESKTOP):
            return
        logger.info("KWin: cleaning up the pointer hiding left by an earlier run")
        self._release_inactivity_duration()
        if self._enabled_by_user() or not self._loaded():
            self._reconfigure()
        else:
            self._unload()

    def _claim_inactivity_duration(self) -> None:
        if self._duration_is_users():
            return
        self._kwinrc.write(EFFECT_GROUP, INACTIVITY_DURATION, IDLE_SECONDS)
        self._kwinrc.write(EFFECT_GROUP, SET_BY_KASUAL_DESKTOP, IDLE_SECONDS)

    def _release_inactivity_duration(self) -> None:
        if not self._duration_is_users():
            self._kwinrc.delete(EFFECT_GROUP, INACTIVITY_DURATION)
        if self._kwinrc.read(EFFECT_GROUP, SET_BY_KASUAL_DESKTOP):
            self._kwinrc.delete(EFFECT_GROUP, SET_BY_KASUAL_DESKTOP)

    def _duration_is_users(self) -> bool:
        current = self._kwinrc.read(EFFECT_GROUP, INACTIVITY_DURATION)
        return current != "" and current != self._kwinrc.read(EFFECT_GROUP, SET_BY_KASUAL_DESKTOP)

    def _enabled_by_user(self) -> bool:
        return self._kwinrc.read(PLUGINS_GROUP, ENABLED_BY_USER) == "true"

    def _loaded(self) -> bool:
        return _answer(self._effects.call("isEffectLoaded", HIDE_CURSOR_EFFECT))

    def _load(self) -> bool:
        return _answer(self._effects.call("loadEffect", HIDE_CURSOR_EFFECT))

    def _unload(self) -> None:
        self._effects.call("unloadEffect", HIDE_CURSOR_EFFECT)
        logger.info("KWin: the pointer stays visible (%s unloaded)", HIDE_CURSOR_EFFECT)

    def _reconfigure(self) -> None:
        self._effects.call("reconfigureEffect", HIDE_CURSOR_EFFECT)
