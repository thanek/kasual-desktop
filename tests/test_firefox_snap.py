import os
import sys

import pytest

import infrastructure.linux.firefox as firefox

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Linux Firefox packaging")


def _on_path(monkeypatch, path):
    monkeypatch.setattr(firefox.shutil, "which", lambda _name: path)


class TestFirefoxIsASnap:
    def test_no_firefox_is_no_snap(self, monkeypatch):
        _on_path(monkeypatch, None)
        assert firefox.firefox_is_a_snap() is False

    def test_a_link_into_snap_is_a_snap(self, monkeypatch):
        _on_path(monkeypatch, "/usr/bin/firefox")
        monkeypatch.setattr(firefox.os.path, "realpath", lambda _p: "/snap/bin/firefox")
        assert firefox.firefox_is_a_snap() is True

    def test_ubuntus_transitional_script_is_a_snap(self, monkeypatch, tmp_path):
        script = tmp_path / "firefox"
        script.write_text("#!/bin/sh\nif ! [ -x /snap/bin/firefox ]; then exit 1; fi\n"
                          "exec /snap/bin/firefox \"$@\"\n")
        _on_path(monkeypatch, str(script))
        assert firefox.firefox_is_a_snap() is True

    def test_a_packaged_launcher_script_is_no_snap(self, monkeypatch, tmp_path):
        script = tmp_path / "firefox"
        script.write_text("#!/bin/sh\nexec /usr/lib64/firefox/firefox \"$@\"\n")
        _on_path(monkeypatch, str(script))
        assert firefox.firefox_is_a_snap() is False

    def test_a_packaged_binary_is_no_snap(self, monkeypatch, tmp_path):
        binary = tmp_path / "firefox"
        binary.write_bytes(b"\x7fELF" + b"/snap/bin/firefox")
        os.chmod(binary, 0o755)
        _on_path(monkeypatch, str(binary))
        assert firefox.firefox_is_a_snap() is False


def _install(tmp_path, *, signed: bool):
    directory = tmp_path / "lib" / "firefox"
    directory.mkdir(parents=True)
    binary = directory / "firefox"
    binary.write_bytes(b"\x7fELF")
    if signed:
        (directory / "libxul.so.sig").write_bytes(b"")
    return directory


class TestFirefoxIsMozillasOwnBuild:
    def test_no_firefox_is_no_mozilla_build(self, monkeypatch):
        _on_path(monkeypatch, None)
        assert firefox.firefox_is_mozillas_own_build() is False

    def test_a_signed_libxul_beside_the_binary_is_mozillas_build(self, monkeypatch, tmp_path):
        directory = _install(tmp_path, signed=True)
        _on_path(monkeypatch, str(directory / "firefox"))
        assert firefox.firefox_is_mozillas_own_build() is True

    def test_a_launcher_script_is_followed_to_the_signed_build(self, monkeypatch, tmp_path):
        directory = _install(tmp_path, signed=True)
        script = tmp_path / "launcher"
        script.write_text(f"#!/bin/sh\nexec {directory}/firefox \"$@\"\n")
        _on_path(monkeypatch, str(script))
        assert firefox.firefox_is_mozillas_own_build() is True

    def test_a_distribution_build_is_not_mozillas(self, monkeypatch, tmp_path):
        directory = _install(tmp_path, signed=False)
        script = tmp_path / "launcher"
        script.write_text(f"#!/bin/sh\nexec {directory}/firefox \"$@\"\n")
        _on_path(monkeypatch, str(script))
        assert firefox.firefox_is_mozillas_own_build() is False


@pytest.fixture
def signed_extension(monkeypatch, tmp_path):
    extension = tmp_path / "kasual-pad.xpi"
    extension.write_bytes(b"signed")
    monkeypatch.setattr(firefox, "SIGNED_PAD_EXTENSION", extension)
    return extension


class TestFirefoxCannotLoadThePadExtension:
    def test_a_distribution_build_loads_it(self, monkeypatch, tmp_path):
        _on_path(monkeypatch, str(_install(tmp_path, signed=False) / "firefox"))
        assert firefox.firefox_cannot_load_the_pad_extension() is False

    def test_mozillas_build_loads_the_signed_one(self, monkeypatch, tmp_path, signed_extension):
        _on_path(monkeypatch, str(_install(tmp_path, signed=True) / "firefox"))
        assert firefox.firefox_cannot_load_the_pad_extension() is False

    def test_mozillas_build_loads_nothing_without_the_signed_one(self, monkeypatch, tmp_path, signed_extension):
        signed_extension.unlink()
        _on_path(monkeypatch, str(_install(tmp_path, signed=True) / "firefox"))
        assert firefox.firefox_cannot_load_the_pad_extension() is True

    def test_a_snap_does_not_load_even_the_signed_one(self, monkeypatch, signed_extension):
        _on_path(monkeypatch, "/snap/bin/firefox")
        assert firefox.firefox_cannot_load_the_pad_extension() is True


class TestPadExtensionForTheProfile:
    def test_mozillas_build_gets_the_signed_one(self, monkeypatch, tmp_path, signed_extension):
        _on_path(monkeypatch, str(_install(tmp_path, signed=True) / "firefox"))
        assert firefox.pad_extension_for_the_profile() == str(signed_extension)

    def test_a_distribution_build_keeps_the_systems(self, monkeypatch, tmp_path, signed_extension):
        _on_path(monkeypatch, str(_install(tmp_path, signed=False) / "firefox"))
        assert firefox.pad_extension_for_the_profile() is None
