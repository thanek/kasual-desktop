"""Where the system itself keeps the user's folders, asked without the File Browser's own code."""

import subprocess
import sys
from pathlib import Path

IN_SIDEBAR_ORDER = ('Desktop', 'Documents', 'Music', 'Pictures', 'Videos', 'Downloads')

if sys.platform == 'win32':
    import ctypes
    import uuid
    from ctypes import wintypes

    _KNOWN_FOLDERS = {
        'Desktop':   'B4BFCC3A-DB2C-424C-B029-7FE99A87C641',
        'Documents': 'FDD39AD0-238F-46AF-ADB4-6C85480369C7',
        'Music':     '4BD8D571-6D19-48D3-BE97-422220080E43',
        'Pictures':  '33E28130-4E1E-4676-835A-98395C3BC3BB',
        'Videos':    '18989B1D-99B5-455B-841C-AB7C74E4DDFC',
        'Downloads': '374DE290-123F-4565-9164-39C4925E467B',
    }

    def _path_of(name: str) -> Path:
        folder_id = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(_KNOWN_FOLDERS[name]).bytes_le)
        found = ctypes.c_void_p()
        ctypes.OleDLL('shell32').SHGetKnownFolderPath(
            ctypes.byref(folder_id), wintypes.DWORD(0), None, ctypes.byref(found))
        try:
            return Path(ctypes.wstring_at(found.value))
        finally:
            ctypes.WinDLL('ole32').CoTaskMemFree(found)
else:
    _XDG_NAMES = {
        'Desktop': 'DESKTOP', 'Documents': 'DOCUMENTS', 'Music': 'MUSIC',
        'Pictures': 'PICTURES', 'Videos': 'VIDEOS', 'Downloads': 'DOWNLOAD',
    }

    def _path_of(name: str) -> Path:
        answer = subprocess.run(['xdg-user-dir', _XDG_NAMES[name]],
                                capture_output=True, text=True, check=True)
        return Path(answer.stdout.strip())


def locate(name: str) -> Path | None:
    """The folder, or None when the user has none of their own by that name."""
    try:
        path = _path_of(name)
    except (OSError, subprocess.CalledProcessError):
        return None
    return path if path.is_dir() and path != Path.home() else None
