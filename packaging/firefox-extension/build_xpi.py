#!/usr/bin/env python3
"""Packs Kasual Desktop Pad into an .xpi to be signed at addons.mozilla.org."""

import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

from extension_version import stamp
from kasual_kit_js import kit_script

EXTENSION_ID = "kasual-pad@consoledesktop.org"
EXTENSION = HERE / EXTENSION_ID
XPI = ROOT / "build" / f"{EXTENSION_ID}.unsigned.xpi"
SOURCES = ROOT / "build" / f"{EXTENSION_ID}.sources.zip"
HOW_TO_BUILD = """# Building Kasual Desktop Pad

Works on Linux, macOS and Windows. The only requirement is Python 3.10 or newer, from
https://www.python.org/downloads/ or the system's packages; nothing else to install.
In this folder run:

    python packaging/firefox-extension/build_xpi.py {version}

The add-on lands in build/{extension}.unsigned.xpi, unpacked in build/firefox-extension/.

The code in packaging/firefox-extension/{extension}/ goes in as it is, neither minified
nor bundled. The script adds three things:

- src/kasual_kit.js, one constant (the height of the hint bar) from lib/kasual_kit/hint_bar_geometry.py
- sounds/, copied from assets/sounds/
- the version number in manifest.json
""".replace("{extension}", EXTENSION_ID)
_CUES_IN_THE_MAKEFILE = re.compile(r"^FIREFOX_EXT_CUES := (.+)$", re.MULTILINE)
_BUILT_HERE = shutil.ignore_patterns("README.md", "sounds", "kasual_kit.js")


def _cues() -> list[str]:
    return _CUES_IN_THE_MAKEFILE.search((ROOT / "Makefile").read_text(encoding="utf-8")).group(1).split()


def _kasual_desktop_version() -> str:
    described = subprocess.run(["git", "describe", "--tags"], cwd=ROOT, capture_output=True, text=True)
    return described.stdout.strip().removeprefix("v")


def build_tree(target: Path, version: str | None = None) -> Path:
    shutil.copytree(EXTENSION, target, ignore=_BUILT_HERE, dirs_exist_ok=True)
    (target / "sounds").mkdir(exist_ok=True)
    for cue in _cues():
        shutil.copyfile(ROOT / "assets" / "sounds" / f"{cue}.wav", target / "sounds" / f"{cue}.wav")
    (target / "src" / "kasual_kit.js").write_text(kit_script(), encoding="utf-8")
    stamp(target / "manifest.json", version or _kasual_desktop_version())
    return target


def pack(tree: Path, xpi: Path) -> None:
    xpi.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(xpi, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(tree.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(tree).as_posix())


def pack_sources(version: str) -> None:
    sources = [HERE / "build_xpi.py", HERE / "extension_version.py", HERE / "kasual_kit_js.py", ROOT / "Makefile",
               ROOT / "lib" / "kasual_kit" / "__init__.py", ROOT / "lib" / "kasual_kit" / "hint_bar_geometry.py",
               *(ROOT / "assets" / "sounds" / f"{cue}.wav" for cue in _cues()),
               *(file for file in EXTENSION.rglob("*")
                 if file.is_file() and not {"sounds", "kasual_kit.js"} & set(file.relative_to(EXTENSION).parts))]
    with zipfile.ZipFile(SOURCES, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(sources):
            archive.write(file, file.relative_to(ROOT).as_posix())
        archive.writestr("README.md", HOW_TO_BUILD.format(version=version))


def main() -> None:
    version = sys.argv[1] if len(sys.argv) > 1 else _kasual_desktop_version()
    tree = ROOT / "build" / "firefox-extension"
    shutil.rmtree(tree, ignore_errors=True)
    pack(build_tree(tree, version), XPI)
    pack_sources(version)
    print(XPI, SOURCES, sep="\n")


if __name__ == "__main__":
    main()
