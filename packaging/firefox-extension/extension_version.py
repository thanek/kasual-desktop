#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path

RELEASE_AND_COMMITS = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:[-~](\d+))?")


def extension_version(kasual_desktop_version: str) -> str | None:
    found = RELEASE_AND_COMMITS.match(kasual_desktop_version)
    if found is None:
        return None
    return ".".join(str(int(part)) for part in found.groups() if part is not None)


def stamp(manifest: Path, kasual_desktop_version: str) -> None:
    version = extension_version(kasual_desktop_version)
    if version is None:
        return
    content = json.loads(manifest.read_text(encoding="utf-8"))
    content["version"] = version
    manifest.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    stamp(Path(sys.argv[1]), sys.argv[2])
