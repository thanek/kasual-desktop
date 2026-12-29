import re

_RELEASE_NUMBER = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")


def release_number(version: str) -> tuple[int, ...] | None:
    found = _RELEASE_NUMBER.match(version)
    return tuple(int(part) for part in found.groups()) if found else None


def is_newer(version: str, than: str) -> bool:
    offered, installed = release_number(version), release_number(than)
    return offered is not None and installed is not None and offered > installed
