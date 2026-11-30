import os

import infrastructure.linux.firefox as firefox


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
