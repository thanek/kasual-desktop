"""Scripts run inside KWin, the only way Plasma 6 lets a client list, raise or move windows."""

import logging
import os
import tempfile

from PyQt6.QtCore import QTimer
from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

logger = logging.getLogger(__name__)

_SERVICE = 'org.kde.KWin'
_PATH = '/Scripting'
_INTERFACE = 'org.kde.kwin.Scripting'

_ONE_SHOT_IS_DONE_AFTER_MS = 500


class KWinScripts:
    def __init__(self) -> None:
        self._scripting = QDBusInterface(
            _SERVICE, _PATH, _INTERFACE, QDBusConnection.sessionBus())
        self._files: dict[str, str] = {}
        self._started_so_far = 0

    def start_engine(self) -> None:
        reply = self._scripting.call('start')
        if reply.type() != QDBusMessage.MessageType.ReplyMessage:
            logger.warning('KWin scripting start() failed: %s', reply.errorMessage())

    def replace(self, plugin: str, script: str) -> bool:
        self.unload(plugin)
        return self._load(plugin, script)

    def start(self, script: str, tag: str) -> str | None:
        self._started_so_far += 1
        plugin = f'consoled_{tag}_{os.getpid()}_{self._started_so_far}'
        return plugin if self._load(plugin, script) else None

    def run_once(self, script: str, tag: str) -> None:
        plugin = self.start(script, tag)
        if plugin is not None:
            QTimer.singleShot(_ONE_SHOT_IS_DONE_AFTER_MS, lambda: self._unload_if_loaded(plugin))

    def unload(self, plugin: str) -> None:
        self._scripting.call('unloadScript', plugin)
        path = self._files.pop(plugin, None)
        if path is not None:
            _delete(path)

    def unload_all(self) -> None:
        for plugin in list(self._files):
            self.unload(plugin)

    def _unload_if_loaded(self, plugin: str) -> None:
        if plugin in self._files:
            self.unload(plugin)

    def _load(self, plugin: str, script: str) -> bool:
        path = _written(script)
        if path is None:
            return False
        reply = self._scripting.call('loadScript', path, plugin)
        if reply.type() != QDBusMessage.MessageType.ReplyMessage:
            logger.error('loadScript failed (%s): %s', plugin, reply.errorMessage())
            _delete(path)
            return False
        self._files[plugin] = path
        self._run_what_was_loaded_since_the_last_start()
        logger.debug('loadScript OK: %s', plugin)
        return True

    def _run_what_was_loaded_since_the_last_start(self) -> None:
        self._scripting.call('start')


def _written(script: str) -> str | None:
    try:
        fd, path = tempfile.mkstemp(suffix='.js', prefix='consoled_')
        with os.fdopen(fd, 'w') as file:
            file.write(script)
        return path
    except OSError as exc:
        logger.error('Could not save KWin script: %s', exc)
        return None


def _delete(path: str) -> None:
    try:
        os.unlink(path)
    except OSError as exc:
        logger.debug('Script cleanup failed (%s): %s', path, exc)
