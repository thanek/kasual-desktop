"""Whether the Firefox and GNOME Shell extensions in use come from the Kasual Desktop under test."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from tests.behavioral.harness.product import REPO_ROOT, Product

GNOME_UUID = 'kasual-helper@consoledesktop.org'
_GNOME_IN_REPO = REPO_ROOT / 'packaging' / 'gnome-extension' / GNOME_UUID
_GNOME_FROM_PACKAGE = Path('/usr/share/gnome-shell/extensions') / GNOME_UUID

_FIREFOX_IN_REPO = REPO_ROOT / 'packaging' / 'firefox-extension' / 'kasual-pad@consoledesktop.org'
_FIREFOX_INSTALLED = Path(
    '/usr/share/mozilla/extensions/{ec8030f7-c20a-464f-9b0e-13a3a9e97384}/kasual-pad@consoledesktop.org')
_FIREFOX_BUILT_AT_INSTALL = ('README.md', 'sounds/', 'src/kasual_kit.js')
_BRIDGE_MANIFESTS = tuple(
    Path(lib) / 'mozilla' / 'native-messaging-hosts' / 'org.consoledesktop.kasual_desktop.json'
    for lib in ('/usr/lib', '/usr/lib64'))

_OWNER_QUERY = {
    'rpm': lambda path: ['rpm', '-qf', '--qf', '%{NAME}\n', path],
    'dpkg': lambda path: ['dpkg-query', '-S', path],
    'pacman': lambda path: ['pacman', '-Qqo', path],
}
_VERIFY = {
    'rpm': lambda package: ['rpm', '-V', '--nomtime', '--nomode', '--nouser', '--nogroup', package],
    'dpkg': lambda package: ['dpkg', '--verify', package],
    'pacman': lambda package: ['pacman', '-Qkk', package],
}
_NFPM_ARCH_MTREE_NOISE = ('(Modification time mismatch)', '(Permissions mismatch)')


def firefox_extension_is_from(product: Product) -> bool:
    if _bridges() != [product.bridge]:
        return False
    if product.is_installed:
        return not _changes_since_installed(_firefox_files())
    return _has_the_files_of(_FIREFOX_IN_REPO, _FIREFOX_INSTALLED, skipping=_FIREFOX_BUILT_AT_INSTALL)


def firefox_extension_state() -> str:
    changes = _changes_since_installed(_firefox_files()) or ['none']
    return (f'Firefox starts the bridge {", ".join(map(str, _bridges())) or "from nowhere"}; '
            f'changes to the package: {"; ".join(changes)}')


def gnome_helper_is_from(product: Product) -> bool:
    loaded = loaded_gnome_helper()
    if loaded is None:
        return False
    if product.is_installed:
        return loaded == _GNOME_FROM_PACKAGE and not _changes_since_installed([loaded])
    return _has_the_files_of(_GNOME_IN_REPO, loaded)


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


def _firefox_files() -> list[Path]:
    return [_FIREFOX_INSTALLED, *(manifest for manifest in _BRIDGE_MANIFESTS if manifest.is_file())]


def _has_the_files_of(source: Path, installed: Path, skipping: tuple[str, ...] = ()) -> bool:
    for file in source.rglob('*'):
        relative = file.relative_to(source).as_posix()
        if file.is_dir() or relative.startswith(skipping):
            continue
        copy = installed / relative
        if not copy.is_file() or copy.read_bytes() != file.read_bytes():
            return False
    return True


def _changes_since_installed(paths: list[Path]) -> list[str]:
    manager = next((name for name in _OWNER_QUERY if shutil.which(name)), None)
    if manager is None:
        return ['no rpm, dpkg or pacman to verify the package with']
    return [change for path in paths for change in _changes(path, manager)]


def _changes(path: Path, manager: str) -> list[str]:
    owner = subprocess.run(_OWNER_QUERY[manager](str(path)), capture_output=True, text=True)
    if owner.returncode != 0:
        return [f'{path} belongs to no package']
    package = owner.stdout.split(':')[0].split(',')[0].strip()
    verified = subprocess.run(_VERIFY[manager](package), capture_output=True, text=True)
    report = (verified.stdout + verified.stderr).splitlines()
    return [line.strip() for line in report
            if str(path) in line and not line.endswith(_NFPM_ARCH_MTREE_NOISE)]
