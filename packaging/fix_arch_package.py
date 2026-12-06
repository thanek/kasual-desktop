#!/usr/bin/env python3
import gzip
import io
import re
import subprocess
import sys
import tarfile

PERMISSION_BITS = 0o7777
MTREE = '.MTREE'
MTREE_MODE = re.compile(rb'\bmode=([0-7]+)')


def _permissions_only(mode: int) -> int:
    return mode & PERMISSION_BITS


def _mtree_with_permissions_only(compressed: bytes) -> bytes:
    def strip(match: re.Match) -> bytes:
        return b'mode=%o' % _permissions_only(int(match.group(1), 8))
    return gzip.compress(MTREE_MODE.sub(strip, gzip.decompress(compressed)), mtime=0)


def _read(path: str) -> tarfile.TarFile:
    unpacked = subprocess.run(['zstd', '-dcq', path], check=True, capture_output=True).stdout
    return tarfile.open(fileobj=io.BytesIO(unpacked))


def _repacked(package: tarfile.TarFile) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w', format=package.format) as repacked:
        for member in package.getmembers():
            data = package.extractfile(member).read() if member.isfile() else None
            member.mode = _permissions_only(member.mode)
            if member.name == MTREE:
                data = _mtree_with_permissions_only(data)
                member.size = len(data)
            repacked.addfile(member, io.BytesIO(data) if data is not None else None)
    return out.getvalue()


def main(path: str) -> None:
    repacked = _repacked(_read(path))
    subprocess.run(['zstd', '-qf', '-19', '-o', path], input=repacked, check=True)


if __name__ == '__main__':
    main(sys.argv[1])
