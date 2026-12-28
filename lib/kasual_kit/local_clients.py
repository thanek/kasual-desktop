"""Clients of a QLocalServer, whose handlers Python would drop along with an unreferenced wrapper."""

from PyQt6.QtNetwork import QLocalSocket

_kept_from_garbage_collection: set[QLocalSocket] = set()


def keep_until_disconnected(client: QLocalSocket) -> None:
    _kept_from_garbage_collection.add(client)
    client.disconnected.connect(lambda: _forget(client))


def _forget(client: QLocalSocket) -> None:
    _kept_from_garbage_collection.discard(client)
    client.deleteLater()
