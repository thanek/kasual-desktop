from pathlib import Path

_MARKER = "pyproject.toml"


def project_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / _MARKER).is_file():
            return parent
    raise FileNotFoundError(f"Could not locate {_MARKER} above {here}")


def asset_dir(name: str) -> Path:
    return project_root() / "assets" / name
