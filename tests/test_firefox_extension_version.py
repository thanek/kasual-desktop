import importlib.util
import json
from pathlib import Path

_STAMPER = Path(__file__).resolve().parents[1] / "packaging" / "firefox-extension" / "extension_version.py"
_spec = importlib.util.spec_from_file_location("extension_version", _STAMPER)
extension_version = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(extension_version)


def test_a_release_keeps_its_version():
    assert extension_version.extension_version("1.4.0") == "1.4.0"


def test_commits_past_a_release_count_up_so_firefox_drops_its_cached_messages():
    assert extension_version.extension_version("1.4.0-8-g1ad6cc3") == "1.4.0.8"
    assert extension_version.extension_version("1.4.0~8_g1ad6cc3") == "1.4.0.8"


def test_a_version_firefox_could_not_read_is_left_out():
    assert extension_version.extension_version("unknown") is None


def test_the_manifest_gets_the_version(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"name": "Kasual Desktop Pad", "version": "0.1.0"}))

    extension_version.stamp(manifest, "1.4.0-8-g1ad6cc3")

    assert json.loads(manifest.read_text()) == {"name": "Kasual Desktop Pad", "version": "1.4.0.8"}


def test_an_unreadable_version_leaves_the_manifest_alone(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"version": "0.1.0"}')

    extension_version.stamp(manifest, "unknown")

    assert manifest.read_text() == '{"version": "0.1.0"}'
