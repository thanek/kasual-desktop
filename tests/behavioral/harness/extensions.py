"""Whether the Firefox and GNOME Shell extensions in use are this repository's own."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from infrastructure.linux.firefox import pad_extension_for_the_profile
from tests.behavioral.harness.product import REPO_ROOT

GNOME_UUID = 'kasual-helper@consoledesktop.org'
_GNOME_IN_REPO = REPO_ROOT / 'packaging' / 'gnome-extension' / GNOME_UUID
GNOME_IN_PACKAGE = Path('/usr/share/gnome-shell/extensions') / GNOME_UUID

_FIREFOX_IN_REPO = REPO_ROOT / 'packaging' / 'firefox-extension' / 'kasual-pad@consoledesktop.org'
_FIREFOX_INSTALLED = Path(
    '/usr/share/mozilla/extensions/{ec8030f7-c20a-464f-9b0e-13a3a9e97384}/kasual-pad@consoledesktop.org')
_FIREFOX_BUILT_AT_INSTALL = ('README.md', 'sounds/', 'src/kasual_kit.js')
_BRIDGE_MANIFESTS = tuple(
    Path(lib) / 'mozilla' / 'native-messaging-hosts' / 'org.consoledesktop.kasual_desktop.json'
    for lib in ('/usr/lib', '/usr/lib64'))
_REPO_BRIDGE = REPO_ROOT / 'apps' / 'web' / 'kasual_desktop_bridge.py'


def firefox_extension_is_installed() -> bool:
    bridges = _bridges()
    return ((_FIREFOX_INSTALLED / 'manifest.json').is_file()
            and bool(bridges) and all(bridge.is_file() for bridge in bridges))


def firefox_extension_is_the_repos() -> bool:
    return _bridges() == [_REPO_BRIDGE] and _has_the_files_of(
        _FIREFOX_IN_REPO, _FIREFOX_INSTALLED, skipping=_FIREFOX_BUILT_AT_INSTALL)


def firefox_extension_in_use() -> str:
    if signed := pad_extension_for_the_profile():
        return f'the signed one, {_version_of_the_packed(Path(signed))} from {signed}'
    if firefox_extension_is_the_repos():
        return f'the repo\'s, bridge {_REPO_BRIDGE}'
    bridges = ', '.join(str(bridge) for bridge in _bridges())
    return f'the system\'s from {_FIREFOX_INSTALLED}, bridge {bridges}'


def _version_of_the_packed(extension: Path) -> str:
    with zipfile.ZipFile(extension) as archive:
        return json.loads(archive.read('manifest.json'))['version']


def gnome_helper_is_the_repos() -> bool:
    loaded = loaded_gnome_helper()
    return loaded is not None and _has_the_files_of(_GNOME_IN_REPO, loaded)


def gnome_helper_is_the_packages() -> bool:
    return loaded_gnome_helper() == GNOME_IN_PACKAGE


def loaded_gnome_helper() -> Path | None:
    from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

    shell = QDBusInterface('org.gnome.Shell.Extensions', '/org/gnome/Shell/Extensions',
                           'org.gnome.Shell.Extensions', QDBusConnection.sessionBus())
    reply = shell.call('GetExtensionInfo', GNOME_UUID)
    if reply.type() != QDBusMessage.MessageType.ReplyMessage:
        return None
    path = reply.arguments()[0].get('path')
    return Path(path) if path else None


def _bridges() -> list[Path]:
    manifests = [manifest for manifest in _BRIDGE_MANIFESTS if manifest.is_file()]
    return sorted({Path(json.loads(manifest.read_text())['path']) for manifest in manifests})


def _has_the_files_of(source: Path, installed: Path, skipping: tuple[str, ...] = ()) -> bool:
    for file in source.rglob('*'):
        relative = file.relative_to(source).as_posix()
        if file.is_dir() or relative.startswith(skipping):
            continue
        copy = installed / relative
        if not copy.is_file() or copy.read_bytes() != file.read_bytes():
            return False
    return True
