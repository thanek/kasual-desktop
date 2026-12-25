"""Tests for how LayerShellQt is found."""

from pathlib import Path
from unittest.mock import patch

import pytest

from infrastructure.linux.wayland import layer_shell


@pytest.fixture
def plugin_dirs(tmp_path, monkeypatch):
    """A fake Qt plugin root and a fake QT_PLUGIN_PATH root, neither populated."""
    qt_root, extra_root = tmp_path / "qt", tmp_path / "extra"
    monkeypatch.delenv("QT_PLUGIN_PATH", raising=False)
    monkeypatch.setattr(layer_shell.QLibraryInfo, "path",
                        staticmethod(lambda _p: str(qt_root)))
    return qt_root, extra_root


def _install(root: Path) -> Path:
    plugin = root / "wayland-shell-integration" / "liblayer-shell.so"
    plugin.parent.mkdir(parents=True, exist_ok=True)
    plugin.write_bytes(b"")
    return plugin


class TestIntegrationPlugin:
    def test_found_in_this_qt_plugin_directory(self, plugin_dirs):
        qt_root, _ = plugin_dirs
        plugin = _install(qt_root)
        assert layer_shell.integration_plugin() == str(plugin)

    def test_absent_when_this_qt_ships_none(self, plugin_dirs):
        # A pip-installed PyQt6 — a newer Qt bundling its own plugins — answers
        # here with its own directory, which has no layer-shell integration.
        assert layer_shell.integration_plugin() is None

    def test_found_through_qt_plugin_path(self, plugin_dirs, monkeypatch):
        _, extra_root = plugin_dirs
        plugin = _install(extra_root)
        monkeypatch.setenv("QT_PLUGIN_PATH", str(extra_root))
        assert layer_shell.integration_plugin() == str(plugin)

    def test_qt_plugin_path_is_searched_before_this_qt(self, plugin_dirs, monkeypatch):
        qt_root, extra_root = plugin_dirs
        _install(qt_root)
        override = _install(extra_root)
        monkeypatch.setenv("QT_PLUGIN_PATH", str(extra_root))
        assert layer_shell.integration_plugin() == str(override)

    def test_empty_entries_in_qt_plugin_path_are_skipped(self, plugin_dirs, monkeypatch):
        qt_root, _ = plugin_dirs
        plugin = _install(qt_root)
        monkeypatch.setenv("QT_PLUGIN_PATH", "::")
        assert layer_shell.integration_plugin() == str(plugin)


class TestAvailability:
    @pytest.fixture(autouse=True)
    def _forget_cached_result(self):
        before = layer_shell._lib
        layer_shell._lib = None
        yield
        layer_shell._lib = before

    def test_without_the_plugin_the_library_is_never_opened(self, plugin_dirs):
        with patch.object(layer_shell.ctypes, "CDLL") as cdll:
            assert layer_shell.is_available() is False
        cdll.assert_not_called()

    def test_the_plugin_without_its_library_is_not_enough(self, plugin_dirs):
        _install(plugin_dirs[0])
        with patch.object(layer_shell.ctypes, "CDLL", side_effect=OSError("nope")):
            assert layer_shell.is_available() is False

    def test_a_library_without_the_size_setter_counts_unless_sizing_is_needed(self, plugin_dirs):
        _install(plugin_dirs[0])
        with patch.object(layer_shell.ctypes, "CDLL", return_value=_FakeLibWithoutSizing()):
            assert layer_shell.is_available() is True
            assert layer_shell.is_available(with_sizing=True) is False

    def test_a_library_with_the_size_setter_can_size(self, plugin_dirs):
        _install(plugin_dirs[0])
        with patch.object(layer_shell.ctypes, "CDLL", return_value=_FakeLib()):
            assert layer_shell.is_available(with_sizing=True) is True


class _FakeLib:
    """Answers to the mangled LayerShellQt::Window symbols the binding needs."""

    def __getattr__(self, name):
        if name.startswith("_ZN12LayerShellQt"):
            return _FakeFn()
        raise AttributeError(name)


class _FakeLibWithoutSizing(_FakeLib):
    def __getattr__(self, name):
        if name == layer_shell._SYM_SIZE:
            raise AttributeError(name)
        return super().__getattr__(name)


class _FakeFn:
    restype = None
    argtypes = ()
