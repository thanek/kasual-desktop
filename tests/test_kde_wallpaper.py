"""Tests for KdeSystemWallpaper — resolving Plasma's appletsrc to a Wallpaper.

The config path is module-global, so each test points it at a temp file via
monkeypatch; the image files are real temp files (the resolver checks isfile).
"""

import sys

import pytest

from domain.shell.wallpaper import Wallpaper
import infrastructure.kde.display.wallpaper as kw
from infrastructure.kde.display.wallpaper import KdeSystemWallpaper

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Plasma adapter")


@pytest.fixture
def plasma_cfg(tmp_path, monkeypatch):
    """Return a writer for the appletsrc content, pointing the loader at it.

    Also isolates the default-package fallback onto an empty dir, so tests that
    expect no wallpaper aren't rescued by a real ``Next`` package on the host."""
    cfg = tmp_path / "plasma-appletsrc"
    monkeypatch.setattr(kw, "_CFG_PATH", cfg)
    monkeypatch.setattr(kw, "_WALLPAPER_DIRS", (str(tmp_path / "no-wallpapers"),))

    def write(body: str) -> None:
        cfg.write_text(body, encoding="utf-8")

    return write


def _wallpaper_section(image: str) -> str:
    return (
        "[Containments][1][Wallpaper][org.kde.image][General]\n"
        f"Image={image}\n"
    )


class TestDirectFile:
    def test_returns_file_path(self, plasma_cfg, tmp_path):
        img = tmp_path / "bg.png"
        img.write_bytes(b"x")
        plasma_cfg(_wallpaper_section(str(img)))
        assert KdeSystemWallpaper().current() == Wallpaper(image_path=str(img))

    def test_strips_file_uri_scheme(self, plasma_cfg, tmp_path):
        img = tmp_path / "bg.png"
        img.write_bytes(b"x")
        plasma_cfg(_wallpaper_section(f"file://{img}"))
        assert KdeSystemWallpaper().current().image_path == str(img)

    @pytest.mark.parametrize("name, stored", [("my bg.png", "my%20bg.png"), ("50%25.png", "50%25.png")])
    def test_reads_a_uri_encoded_or_not(self, plasma_cfg, tmp_path, name, stored):
        (tmp_path / name).write_bytes(b"x")
        plasma_cfg(_wallpaper_section(f"file://{tmp_path}/{stored}"))
        assert KdeSystemWallpaper().current().image_path == str(tmp_path / name)

    def test_the_last_of_duplicate_keys_wins(self, plasma_cfg, tmp_path):
        img = tmp_path / "bg.png"
        img.write_bytes(b"x")
        plasma_cfg(_wallpaper_section("/gone.png") + f"Image={img}\n")
        assert KdeSystemWallpaper().current().image_path == str(img)

    def test_a_broken_config_is_no_wallpaper(self, plasma_cfg):
        plasma_cfg("no section here\n")
        assert KdeSystemWallpaper().current() is None

    def test_missing_file_is_skipped(self, plasma_cfg, tmp_path):
        plasma_cfg(_wallpaper_section(str(tmp_path / "nope.png")))
        assert KdeSystemWallpaper().current() is None


class TestPackage:
    def test_picks_highest_resolution(self, plasma_cfg, tmp_path):
        images = tmp_path / "pkg" / "contents" / "images"
        images.mkdir(parents=True)
        (images / "1920x1080.jpg").write_bytes(b"x")
        (images / "3840x2160.jpg").write_bytes(b"x")
        (images / "800x600.jpg").write_bytes(b"x")
        plasma_cfg(_wallpaper_section(str(tmp_path / "pkg")))
        assert KdeSystemWallpaper().current().image_path.endswith("3840x2160.jpg")

    def test_empty_package_is_skipped(self, plasma_cfg, tmp_path):
        (tmp_path / "pkg" / "contents" / "images").mkdir(parents=True)
        plasma_cfg(_wallpaper_section(str(tmp_path / "pkg")))
        assert KdeSystemWallpaper().current() is None


class TestNoConfig:
    def test_missing_config_returns_none(self, plasma_cfg):
        # writer not called → the temp path does not exist
        assert KdeSystemWallpaper().current() is None

    def test_no_wallpaper_section_returns_none(self, plasma_cfg):
        plasma_cfg("[Containments][1][General]\nfoo=bar\n")
        assert KdeSystemWallpaper().current() is None


class TestDefaultFallback:
    def test_falls_back_to_default_package(self, plasma_cfg, tmp_path, monkeypatch):
        images = tmp_path / "share" / kw._DEFAULT_PACKAGE / "contents" / "images"
        images.mkdir(parents=True)
        (images / "1920x1080.jpg").write_bytes(b"x")
        (images / "3840x2160.jpg").write_bytes(b"x")
        monkeypatch.setattr(kw, "_WALLPAPER_DIRS", (str(tmp_path / "share"),))
        plasma_cfg("[Containments][1][General]\nfoo=bar\n")
        assert KdeSystemWallpaper().current().image_path.endswith("3840x2160.jpg")
