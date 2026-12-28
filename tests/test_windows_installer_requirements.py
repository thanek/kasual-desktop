"""The Windows installer ships every runtime dependency, each at a pinned version."""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_ONLY_FOR_TESTS = {"pytest", "pytest-qt"}


def _requirements(path: str, encoding: str = "utf-8") -> list[str]:
    lines = (_ROOT / path).read_text(encoding=encoding).splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def _names(requirements: list[str]) -> set[str]:
    return {re.sub(r"[-_.]+", "-", re.split(r"[=<>~!\[; ]", requirement)[0]).lower()
            for requirement in requirements}


_SHIPPED = _requirements("packaging/windows/requirements.txt")


def test_everything_kasual_desktop_runs_on_is_shipped():
    needed = _names(_requirements("requirements.txt", "utf-16")
                    + _requirements("requirements-windows.txt"))

    assert needed - _ONLY_FOR_TESTS <= _names(_SHIPPED)


def test_no_test_tool_is_shipped():
    assert not _ONLY_FOR_TESTS & _names(_SHIPPED)


def test_every_shipped_version_is_pinned():
    assert [line for line in _SHIPPED if not re.fullmatch(r"[\w.-]+==[\w.]+", line)] == []
