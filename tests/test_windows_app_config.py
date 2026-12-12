import sys

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Tests Windows config_root() path resolution; needs os.name == 'nt'",
)

from infrastructure.common.catalog.app_config import apps_dir, config_root, provisioned_marker


class TestConfigRoot:
    def test_config_root_uses_appdata(self, tmp_path, monkeypatch):
        monkeypatch.setenv("APPDATA", str(tmp_path))
        assert config_root() == tmp_path / "kasual-desktop"

    def test_config_root_falls_back_to_home_when_appdata_is_empty(self, tmp_path, monkeypatch):
        monkeypatch.setenv("APPDATA", "")
        monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
        assert config_root() == tmp_path / "AppData" / "Roaming" / "kasual-desktop"

    def test_apps_dir_under_config_root(self, tmp_path, monkeypatch):
        monkeypatch.setenv("APPDATA", str(tmp_path))
        assert apps_dir() == tmp_path / "kasual-desktop" / "apps"

    def test_provisioned_marker_under_config_root(self, tmp_path, monkeypatch):
        monkeypatch.setenv("APPDATA", str(tmp_path))
        assert provisioned_marker() == tmp_path / "kasual-desktop" / ".provisioned"
