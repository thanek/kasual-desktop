#!/usr/bin/env python3
"""
File Browser —  Kasual Deskrop file browsing app
Gamepad navigation: D-pad = moving in different directions, A = confirm/enter, B = cancel,
Y = Home folder, X = folder up, L1 = back, R1 = forward.
"""

import dataclasses
import datetime
import json
import mimetypes
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))

from PyQt6.QtCore import Qt, QPoint, QPointF, QSize, QCoreApplication, QLocale, QObject, QStandardPaths, QTranslator, QT_TRANSLATE_NOOP, pyqtSignal
from PyQt6.QtGui import QColor, QKeyEvent, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QListWidget, QListWidgetItem, QListView, QLabel, QToolButton, QScrollArea,
    QSizePolicy, QStackedWidget,
)
import qtawesome as qta

import dlna as dlna_mod
import fa_icons
import sound_player
import ssdp
from breadcrumb import BreadcrumbBar
from file_size import human_size
from gamepad import BROWSE, MEDIA, drive_with_the_pad
from image_mode import ImageMode
from info_dialog import InfoDialog
from info_mode import InfoMode
from kasual_kit.app_colors import kasual_desktop_colors
from kasual_kit.corners import concentric, kasual_desktop_corners
from kasual_kit.glyphs import glyph_text
from kasual_kit.app_hint_bar import hint_bar_for
from kasual_kit.hints import Button, Hints
from kasual_kit.pad_controls import PadFamily
from kasual_kit.screen import show_fullscreen_where_kasual_is
from kasual_kit.typeface import wear_the_typeface_of_kasual_desktop
import screen_hints
from thumbnails import Thumbnailer, find_thumbnail, is_image
from video_mode import VideoMode

# ── Stałe ─────────────────────────────────────────────────────────────────────

APP_ID = "kasual-file-browser"

HOME = Path.home()
_DLNA = object()  # sentinel for the "Network / DLNA" virtual location


def _is_packaged() -> bool:
    kd_root = Path(__file__).resolve().parent.parent.parent.parent
    return (kd_root / "src" / "_version.txt").is_file()


def _user_folder(location: QStandardPaths.StandardLocation) -> Path:
    folder = Path(QStandardPaths.writableLocation(location))
    return folder if folder.is_dir() else HOME


BOOKMARKS = [
    (QT_TRANSLATE_NOOP("FileBrowser", "Home"), "fa5s.home", HOME),
    (QT_TRANSLATE_NOOP("FileBrowser", "Desktop"), "fa5s.desktop", _user_folder(QStandardPaths.StandardLocation.DesktopLocation)),
    (QT_TRANSLATE_NOOP("FileBrowser", "Documents"), "fa5s.file-alt", _user_folder(QStandardPaths.StandardLocation.DocumentsLocation)),
    (QT_TRANSLATE_NOOP("FileBrowser", "Music"), "fa5s.music", _user_folder(QStandardPaths.StandardLocation.MusicLocation)),
    (QT_TRANSLATE_NOOP("FileBrowser", "Pictures"), "fa5s.image", _user_folder(QStandardPaths.StandardLocation.PicturesLocation)),
    (QT_TRANSLATE_NOOP("FileBrowser", "Videos"), "fa5s.film", _user_folder(QStandardPaths.StandardLocation.MoviesLocation)),
    (QT_TRANSLATE_NOOP("FileBrowser", "Downloads"), "fa5s.download", _user_folder(QStandardPaths.StandardLocation.DownloadLocation)),
    (QT_TRANSLATE_NOOP("FileBrowser", "Network"), "fa5s.network-wired", _DLNA),
]

# Sort keys
SORT_NAME_ASC = "name_asc"
SORT_NAME_DESC = "name_desc"
SORT_DATE_ASC = "date_asc"
SORT_DATE_DESC = "date_desc"

_SORT_OVERLAY_OPTS = [
    (SORT_NAME_ASC,  "Name (A → Z)"),
    (SORT_NAME_DESC, "Name (Z → A)"),
    (SORT_DATE_ASC,  "Date (oldest first)"),
    (SORT_DATE_DESC, "Date (newest first)"),
]

_TOPBAR_HEIGHT = 76
_TOPBAR_BUTTON = 56
_TOPBAR_ICON = 24
_SIDEBAR_WIDTH = 320
_SIDEBAR_ROW_HEIGHT = 60
_SIDEBAR_ICON = 26
_SIDEBAR_FONT = 22
_GRID_ICON = 148
_GRID_CELL = QSize(300, 280)
_GRID_FONT = 20
_LIST_ICON = 48
_LIST_FONT = 24
_STATUSBAR_HEIGHT = 48
_STATUSBAR_FONT = 18
_SORT_ROW_HEIGHT = 56
_SORT_ROW_INSET = 4
_SORT_MENU_WIDTH = 380
_SORT_FONT = 20

FOLDER_CLR = "#ebcb8b"
FILE_CLR = "#81a1c1"


def _dlna_file_icon(mime: str) -> QIcon:
    if mime.startswith("image/"):
        return qta.icon("fa5s.file-image", color=FILE_CLR)
    if mime.startswith("video/"):
        return qta.icon("fa5s.file-video", color=FILE_CLR)
    if mime.startswith("audio/"):
        return qta.icon("fa5s.file-audio", color=FILE_CLR)
    return qta.icon("fa5s.file-alt", color=FILE_CLR)


def _make_thumb_icon(pix: QPixmap, screen_scale: float) -> QIcon:
    side = round(_GRID_ICON * screen_scale)
    if pix.width() > _GRID_ICON or pix.height() > _GRID_ICON:
        pix = pix.scaled(side, side,
                         Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
        pix.setDevicePixelRatio(screen_scale)
    canvas = QPixmap(side, side)
    canvas.setDevicePixelRatio(screen_scale)
    canvas.fill(Qt.GlobalColor.transparent)
    drawn = pix.deviceIndependentSize()
    painter = QPainter(canvas)
    painter.drawPixmap(QPointF((_GRID_ICON - drawn.width()) / 2, _GRID_ICON - drawn.height()), pix)
    painter.end()
    return QIcon(canvas)


def _sort_entries(entries: list, sort_key: str, folders_first: bool) -> list:
    dirs = [e for e in entries if e.is_dir()]
    files = [e for e in entries if not e.is_dir()]

    use_date = sort_key in (SORT_DATE_ASC, SORT_DATE_DESC)
    reverse = sort_key in (SORT_NAME_DESC, SORT_DATE_DESC)

    def key_fn(e):
        try:
            return e.stat().st_ctime if use_date else e.name.lower()
        except OSError:
            return 0 if use_date else ""

    dirs.sort(key=key_fn, reverse=reverse)
    files.sort(key=key_fn, reverse=reverse)

    if folders_first:
        return dirs + files
    combined = dirs + files
    combined.sort(key=key_fn, reverse=reverse)
    return combined


def _media_mode_for(path: Path):
    mime = mimetypes.guess_type(str(path))[0] or ""
    if mime.startswith("image/"):
        return ImageMode(path)
    if mime.startswith("video/"):
        return VideoMode(path)
    if mime.startswith("audio/"):
        return VideoMode(path, is_audio=True, thumbnail=find_thumbnail(path))
    return InfoMode(path)


_CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "kasual"
_DLNA_CACHE_FILE = _CACHE_DIR / "file_browser_dlna_servers.json"
_DLNA_CACHE_TTL = 3600  # seconds
_SORT_SETTINGS_FILE = _CACHE_DIR / "file_browser_sort_settings.json"


def _load_dlna_cache() -> tuple[list, float]:
    """Return (servers, timestamp). servers=[] and timestamp=0 if no cache."""
    try:
        data = json.loads(_DLNA_CACHE_FILE.read_text())
        return data["servers"], float(data["timestamp"])
    except Exception:
        return [], 0.0


def _save_dlna_cache(servers: list) -> None:
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _DLNA_CACHE_FILE.write_text(
            json.dumps({"timestamp": time.time(), "servers": servers})
        )
    except Exception:
        pass


def _load_sort_settings() -> tuple[dict, tuple[str, bool]]:
    """Return (path_settings, dlna_sort). path_settings maps Path → (sort_key, folders_first)."""
    try:
        data = json.loads(_SORT_SETTINGS_FILE.read_text())
        path_settings = {
            Path(k): (v[0], bool(v[1]))
            for k, v in data.get("paths", {}).items()
        }
        raw_dlna = data.get("dlna", [SORT_NAME_ASC, True])
        dlna_sort = (raw_dlna[0], bool(raw_dlna[1]))
        return path_settings, dlna_sort
    except Exception:
        return {}, (SORT_NAME_ASC, True)


def _save_sort_settings(path_settings: dict, dlna_sort: tuple[str, bool]) -> None:
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _SORT_SETTINGS_FILE.write_text(json.dumps({
            "paths": {str(k): list(v) for k, v in path_settings.items()},
            "dlna": list(dlna_sort),
        }))
    except Exception:
        pass


@dataclasses.dataclass
class DlnaServer:
    name: str
    location: str  # device descriptor URL


@dataclasses.dataclass
class DlnaLocation:
    server_name: str
    control_url: str
    container_id: str
    title: str
    parent: 'DlnaLocation | None'


class _DlnaSignal(QObject):
    results = pyqtSignal(list)


class _AsyncResult(QObject):
    ready = pyqtSignal(object)


class _ThumbSignal(QObject):
    ready = pyqtSignal(int, int, bytes)  # row, gen, data


_DLNA_THUMB_SEM = threading.Semaphore(4)


def _run_dlna_thumb(url: str, row: int, gen: int, sig: _ThumbSignal) -> None:
    with _DLNA_THUMB_SEM:
        data = dlna_mod.fetch_thumbnail(url)
    sig.ready.emit(row, gen, data)


class _ServerIconSignal(QObject):
    ready = pyqtSignal(int, bytes)  # row, data


def _run_server_icon(url: str, row: int, sig: _ServerIconSignal) -> None:
    data = dlna_mod.fetch_thumbnail(url)
    sig.ready.emit(row, data)


# ── Main window ───────────────────────────────────────────────────────────────

_FOCUS_HINTS = {
    "main": screen_hints.FILES,
    "sidebar": screen_hints.SIDEBAR,
    "topbar": screen_hints.TOPBAR,
    "sort_overlay": screen_hints.SORT_MENU,
}

_MEDIA_HINTS = {
    ImageMode: screen_hints.IMAGE,
    VideoMode: screen_hints.VIDEO,
    InfoMode: screen_hints.INFO,
}


def _sort_overlay_radius() -> int:
    return kasual_desktop_corners().menu(_SORT_ROW_HEIGHT, _SORT_ROW_INSET)


class FileBrowserWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle(self.tr("File Browser"))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._colors = kasual_desktop_colors()

        # Navigation state
        self._history: list[Path] = []
        self._future: list[Path] = []
        self._current: Path = HOME

        # Sort settings: path → (sort_key, folders_first)
        self._sort_settings, self._dlna_sort = _load_sort_settings()
        self._sort_overlay_idx = 0
        self._focus_before_sort = "main"

        # Focus mode: "topbar" | "sidebar" | "main" | "sort_overlay"
        self._focus = "main"
        self._topbar_idx = 0
        self._sidebar_idx = 0
        self._main_idx = 0
        self._icon_mode = True

        # Media viewer state
        self._listener = None
        self._media_mode = None
        self._media_file_idx = 0

        # Thumbnails: URI → number of row in the current listing
        self._pending_thumbs: dict[str, int] = {}
        self._thumbnailer = Thumbnailer(self)
        self._thumbnailer.ready.connect(self._on_thumbnails_ready)

        # DLNA thumbnails
        self._dlna_browse_gen = 0
        self._dlna_thumb_sig: _ThumbSignal | None = None
        self._server_icon_sig: _ServerIconSignal | None = None

        self._focus_after: str | None = None

        self._central = QWidget()
        central = self._central
        central.setStyleSheet(f"background-color: {self._colors.backdrop};")
        self._stack = QStackedWidget()
        self._stack.addWidget(central)
        self.setCentralWidget(self._stack)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_topbar())

        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        content.addWidget(self._build_sidebar())
        content.addWidget(self._build_main(), stretch=1)
        root.addLayout(content, stretch=1)
        root.addWidget(self._build_statusbar())

        self._build_sort_overlay()
        self._hint_bar = hint_bar_for(self, screen_hints.translated)
        self._kasual_desktop_in_front = False
        self._media_wants_hints = True
        self._apply_icon_mode()
        self._navigate(HOME, add_to_history=False)
        self._update_focus()
        self.setFocus()

    # ── Hint bar ──────────────────────────────────────────────────────────

    def show_glyphs_for(self, family: PadFamily) -> None:
        self._hint_bar.use_family(family)
        self._name_the_sort_button_for(family)

    def pad_used(self) -> None:
        self._hint_bar.pad_used()

    def _name_the_sort_button_for(self, family: PadFamily) -> None:
        self._sort_btn.setToolTip(self.tr("Sort ({button})").format(button=glyph_text(Button.X, family)))

    def step_aside_for_kasual_desktop(self, kasual_desktop_in_front: bool) -> None:
        self._kasual_desktop_in_front = kasual_desktop_in_front
        self._show_or_hide_the_hint_bar()

    def _let_the_media_decide_on_hints(self, wanted: bool) -> None:
        self._media_wants_hints = wanted
        self._show_or_hide_the_hint_bar()

    def _show_or_hide_the_hint_bar(self) -> None:
        self._hint_bar.setVisible(self._media_wants_hints and not self._kasual_desktop_in_front)

    def _refresh_hints(self) -> None:
        self._hint_bar.show_hints(self._hints_for_what_is_on_screen())

    def _hints_for_what_is_on_screen(self) -> Hints:
        if self._media_mode is not None:
            return _MEDIA_HINTS.get(type(self._media_mode), screen_hints.INFO)
        return _FOCUS_HINTS[self._focus]

    # ── Top bar ───────────────────────────────────────────────────────────

    def _build_topbar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(_TOPBAR_HEIGHT)
        bar.setStyleSheet(f"background-color: {self._colors.chrome};")

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(8)

        self._topbar_buttons: list[QToolButton] = []
        defs = [
            (self.tr("Home (Y)"), self.go_home),
            (self.tr("Back (L1)"), self.go_back),
            (self.tr("Forward (R1)"), self.go_forward),
            (self.tr("Up (X)"), self.go_up),
        ]
        for tooltip, callback in defs:
            btn = QToolButton()
            btn.setFixedSize(_TOPBAR_BUTTON, _TOPBAR_BUTTON)
            btn.setIconSize(QSize(_TOPBAR_ICON, _TOPBAR_ICON))
            btn.setToolTip(tooltip)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(callback)
            layout.addWidget(btn)
            self._topbar_buttons.append(btn)

        layout.addSpacing(8)

        self._breadcrumb = BreadcrumbBar(self._navigate, self._colors)
        scroll_area = QScrollArea()
        scroll_area.setWidget(self._breadcrumb)
        scroll_area.setWidgetResizable(True)
        scroll_area.setFixedHeight(_TOPBAR_BUTTON)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        layout.addWidget(scroll_area, stretch=1)

        layout.addSpacing(8)

        self._view_btn = QToolButton()
        self._view_btn.setFixedSize(_TOPBAR_BUTTON, _TOPBAR_BUTTON)
        self._view_btn.setIconSize(QSize(_TOPBAR_ICON, _TOPBAR_ICON))
        self._view_btn.setToolTip(self.tr("Toggle view (list/icons)"))
        self._view_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._view_btn.clicked.connect(self._toggle_view_mode)
        layout.addWidget(self._view_btn)
        self._topbar_buttons.append(self._view_btn)

        self._sort_btn = QToolButton()
        self._sort_btn.setFixedSize(_TOPBAR_BUTTON, _TOPBAR_BUTTON)
        self._sort_btn.setIconSize(QSize(_TOPBAR_ICON, _TOPBAR_ICON))
        self._name_the_sort_button_for(PadFamily.XBOX)
        self._sort_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._sort_btn.clicked.connect(self._show_sort_overlay)
        layout.addWidget(self._sort_btn)
        self._topbar_buttons.append(self._sort_btn)

        self._refresh_topbar_style()
        return bar

    def _refresh_topbar_style(self) -> None:
        radius = kasual_desktop_corners().control(_TOPBAR_BUTTON)
        for i, (btn, glyph) in enumerate(zip(self._topbar_buttons, self._topbar_glyphs())):
            selected = (
                (self._focus == "topbar" and i == self._topbar_idx) or
                (self._focus == "sort_overlay" and btn is self._sort_btn)
            )
            if selected:
                btn.setStyleSheet(
                    f"QToolButton {{ background: {self._colors.chosen_face};"
                    f" border: 2px solid {self._colors.chosen_rim}; border-radius: {radius}px; }}"
                )
            else:
                btn.setStyleSheet(f"""
                    QToolButton {{ background: {self._colors.button}; border: none; border-radius: {radius}px; }}
                    QToolButton:hover {{ background: {self._colors.button_hover}; }}
                    QToolButton:disabled {{ background: transparent; }}
                """)
            btn.setIcon(qta.icon(glyph, color=self._colors.chosen_ink if selected else self._colors.text,
                                 color_disabled=self._colors.text_unavailable))

    def _topbar_glyphs(self) -> tuple[str, ...]:
        other_view = "fa5s.list" if self._icon_mode else "fa5s.th-large"
        return ("fa5s.home", "fa5s.arrow-left", "fa5s.arrow-right", "fa5s.level-up-alt",
                other_view, "fa5s.sort")

    # ── Sidebar ──────────────────────────────────────────────────────────

    def _build_sidebar(self) -> QWidget:
        panel = QWidget()
        panel.setFixedWidth(_SIDEBAR_WIDTH)
        panel.setObjectName("sidebar")
        panel.setStyleSheet(
            f"#sidebar {{ background-color: {self._colors.chrome};"
            f" border-right: 1px solid {self._colors.surface_hi}; }}"
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 16, 12, 16)
        layout.setSpacing(6)

        self._sidebar_buttons: list[QToolButton] = []
        for name, icon_name, path in BOOKMARKS:
            btn = QToolButton()
            btn.setText("  " + QCoreApplication.translate("FileBrowser", name))
            btn.setIconSize(QSize(_SIDEBAR_ICON, _SIDEBAR_ICON))
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.setFixedHeight(_SIDEBAR_ROW_HEIGHT)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(lambda _, p=path: self._navigate(p))
            layout.addWidget(btn)
            self._sidebar_buttons.append(btn)

        layout.addStretch()
        self._refresh_sidebar_style()
        return panel

    def _refresh_sidebar_style(self) -> None:
        for i, (_, icon_name, path) in enumerate(BOOKMARKS):
            btn = self._sidebar_buttons[i]
            focused = (self._focus == "sidebar" and i == self._sidebar_idx)
            btn.setIcon(qta.icon(icon_name, color=self._colors.chosen_ink if focused else self._colors.accent))
            if path is _DLNA:
                active = self._current is _DLNA or isinstance(self._current, DlnaLocation)
            else:
                active = (self._current == path)
            btn.setStyleSheet(self._sidebar_row_style(focused=focused, active=active))

    def _sidebar_row_style(self, *, focused: bool, active: bool) -> str:
        colors = self._colors
        if focused:
            face, ink, rim = colors.chosen_face, colors.chosen_ink, colors.chosen_rim
        else:
            face, ink, rim = colors.button if active else "transparent", colors.text, "transparent"
        hover = "" if focused else f"QToolButton:hover {{ background: {colors.button_hover}; }}"
        return f"""
            QToolButton {{
                background: {face};
                color: {ink};
                border: 2px solid {rim};
                border-radius: {kasual_desktop_corners().row_radius}px;
                text-align: left;
                font-size: {_SIDEBAR_FONT}px;
                font-weight: {"600" if focused or active else "normal"};
                padding: 0 12px;
            }}
            {hover}
        """

    # ── File list ──────────────────────────────────────────────────────────

    def _build_main(self) -> QWidget:
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(12, 12, 12, 0)
        layout.setSpacing(0)

        self._file_list = QListWidget()
        self._file_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._file_list.setResizeMode(QListView.ResizeMode.Adjust)
        self._file_list.currentRowChanged.connect(self._on_selection_changed)
        layout.addWidget(self._file_list)
        return container

    def _file_list_style(self, font: int, item_spacing: str) -> str:
        colors = self._colors
        return f"""
            QListWidget {{
                background: transparent; border: none; outline: 0;
                color: {colors.text}; font-size: {font}px;
            }}
            QListWidget::item {{
                {item_spacing}
                border: 2px solid transparent;
                border-radius: {kasual_desktop_corners().row_radius}px;
            }}
            QListWidget::item:selected {{
                background: {colors.chosen_face}; color: {colors.chosen_ink};
                border-color: {colors.chosen_rim};
            }}
            QListWidget::item:selected:!active {{
                background: {colors.button}; color: {colors.text}; border-color: transparent;
            }}
            QListWidget::item:hover:!selected {{ background: {colors.surface_hi}; }}
        """

    def _apply_icon_mode(self) -> None:
        self._file_list.setViewMode(QListView.ViewMode.IconMode)
        self._file_list.setIconSize(QSize(_GRID_ICON, _GRID_ICON))
        self._file_list.setGridSize(_GRID_CELL)
        self._file_list.setWrapping(True)
        self._file_list.setWordWrap(True)
        self._file_list.setUniformItemSizes(False)
        self._file_list.setStyleSheet(self._file_list_style(_GRID_FONT, "padding: 6px 0; margin: 4px 0;"))

    def _apply_list_mode(self) -> None:
        self._file_list.setViewMode(QListView.ViewMode.ListMode)
        self._file_list.setIconSize(QSize(_LIST_ICON, _LIST_ICON))
        self._file_list.setGridSize(QSize())
        self._file_list.setWrapping(False)
        self._file_list.setWordWrap(False)
        self._file_list.setUniformItemSizes(False)
        self._file_list.setStyleSheet(self._file_list_style(_LIST_FONT, "padding: 14px 16px; margin-bottom: 2px;"))

    def _toggle_view_mode(self) -> None:
        self._icon_mode = not self._icon_mode
        if self._icon_mode:
            self._apply_icon_mode()
        else:
            self._apply_list_mode()
        self._refresh_topbar_style()

    # ── Bottom status bar ───────────────────────────────────────────────────

    def _build_statusbar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(_STATUSBAR_HEIGHT)
        bar.setStyleSheet(
            f"background-color: {self._colors.chrome};"
            f"border-top: 1px solid {self._colors.surface_hi};"
        )
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)

        self._status_lbl = QLabel()
        self._status_lbl.setStyleSheet(
            f"color: {self._colors.text_caption}; font-size: {_STATUSBAR_FONT}px;"
            " background: transparent; border: none;"
        )
        layout.addWidget(self._status_lbl)
        layout.addStretch()

        return bar

    # ── Navigation ─────────────────────────────────────────────────────────────

    def _navigate(self, path, add_to_history: bool = True) -> None:
        if path is _DLNA:
            self._browse_dlna(add_to_history)
            return
        if isinstance(path, DlnaLocation):
            self._enter_dlna_container(path, add_to_history)
            return
        if not path.exists() or not path.is_dir():
            return
        if not os.access(path, os.R_OK | os.X_OK):
            InfoDialog.show_message(
                self.tr("You don't have permission to open:\n{path}").format(path=path),
                self,
            )
            return
        if add_to_history and path != self._current:
            self._history.append(self._current)
            self._future.clear()
        self._current = path
        self._refresh_listing()
        self._breadcrumb.set_path(path)
        self._refresh_nav_button_state()
        self._refresh_sidebar_style()

    def _effective_sort(self) -> tuple[str, bool]:
        if isinstance(self._current, DlnaLocation):
            return self._dlna_sort
        if not isinstance(self._current, Path):
            return (SORT_NAME_ASC, True)
        p = self._current
        while True:
            if p in self._sort_settings:
                return self._sort_settings[p]
            parent = p.parent
            if parent == p:
                break
            p = parent
        return (SORT_NAME_ASC, True)

    def _dlna_sort_criteria(self) -> str:
        sort_key, _ = self._dlna_sort
        return {
            SORT_NAME_ASC:  "+dc:title",
            SORT_NAME_DESC: "-dc:title",
            SORT_DATE_ASC:  "+dc:date",
            SORT_DATE_DESC: "-dc:date",
        }.get(sort_key, "")

    def _apply_sort(self, sort_key: str, folders_first: bool) -> None:
        if isinstance(self._current, Path):
            self._sort_settings[self._current] = (sort_key, folders_first)
            _save_sort_settings(self._sort_settings, self._dlna_sort)
            self._refresh_listing()
        elif isinstance(self._current, DlnaLocation):
            self._dlna_sort = (sort_key, folders_first)
            _save_sort_settings(self._sort_settings, self._dlna_sort)
            self._enter_dlna_container(self._current, add_to_history=False)

    def _build_sort_overlay(self) -> None:
        self._sort_overlay = QWidget(self._central)
        self._sort_overlay.setVisible(False)
        self._sort_overlay.setObjectName("sortoverlay")
        self._sort_overlay.setStyleSheet(
            f"#sortoverlay {{ background: {self._colors.card_solid}; border: 1px solid {self._colors.surface_hi};"
            f" border-radius: {_sort_overlay_radius()}px; }}"
        )
        layout = QVBoxLayout(self._sort_overlay)
        layout.setContentsMargins(*[_SORT_ROW_INSET] * 4)
        layout.setSpacing(0)

        self._sort_overlay_items: list[QLabel] = []
        for _ , label in _SORT_OVERLAY_OPTS:
            lbl = QLabel(label)
            lbl.setFixedHeight(_SORT_ROW_HEIGHT)
            lbl.setContentsMargins(18, 0, 36, 0)
            layout.addWidget(lbl)
            self._sort_overlay_items.append(lbl)

        sep = QWidget()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {self._colors.surface_hi}; border: none;")
        layout.addWidget(sep)

        ff_lbl = QLabel()
        ff_lbl.setFixedHeight(_SORT_ROW_HEIGHT)
        ff_lbl.setContentsMargins(18, 0, 36, 0)
        layout.addWidget(ff_lbl)
        self._sort_overlay_items.append(ff_lbl)

        self._sort_overlay.setFixedWidth(_SORT_MENU_WIDTH)
        self._sort_overlay.adjustSize()

    def _show_sort_overlay(self) -> None:
        self._focus_before_sort = self._focus
        sort_key, _ = self._effective_sort()
        keys = [k for k, _ in _SORT_OVERLAY_OPTS]
        self._sort_overlay_idx = keys.index(sort_key) if sort_key in keys else 0
        self._refresh_sort_overlay_items()
        self._sort_overlay.adjustSize()
        btn_pos = self._sort_btn.mapTo(self._central, QPoint(0, self._sort_btn.height()))
        x = btn_pos.x() + self._sort_btn.width() - self._sort_overlay.width()
        self._sort_overlay.move(x, btn_pos.y())
        self._sort_overlay.raise_()
        self._sort_overlay.show()
        self._focus = "sort_overlay"
        self._refresh_topbar_style()
        self._refresh_hints()

    def _hide_sort_overlay(self) -> None:
        self._sort_overlay.hide()
        self._focus = self._focus_before_sort
        self._update_focus()

    def _refresh_sort_overlay_items(self) -> None:
        sort_key, folders_first = self._effective_sort()
        for i, (key, label) in enumerate(_SORT_OVERLAY_OPTS):
            prefix = "✓  " if key == sort_key else "    "
            self._sort_overlay_items[i].setText(prefix + label)
        ff_prefix = "✓  " if folders_first else "    "
        self._sort_overlay_items[-1].setText(ff_prefix + self.tr("Folders first"))
        self._refresh_sort_overlay_style()

    def _refresh_sort_overlay_style(self) -> None:
        radius = concentric(_sort_overlay_radius(), _SORT_ROW_INSET)
        for i, lbl in enumerate(self._sort_overlay_items):
            if i == self._sort_overlay_idx:
                lbl.setStyleSheet(
                    f"color: {self._colors.chosen_ink}; background: {self._colors.chosen_face};"
                    f" font-size: {_SORT_FONT}px;"
                    f" border-radius: {radius}px;"
                )
            else:
                lbl.setStyleSheet(
                    f"color: {self._colors.text}; background: transparent; font-size: {_SORT_FONT}px;"
                )

    def _activate_sort_overlay_item(self) -> None:
        idx = self._sort_overlay_idx
        n_sorts = len(_SORT_OVERLAY_OPTS)
        if idx < n_sorts:
            sort_key = _SORT_OVERLAY_OPTS[idx][0]
            _, folders_first = self._effective_sort()
            self._apply_sort(sort_key, folders_first)
            self._hide_sort_overlay()
        else:
            sort_key, folders_first = self._effective_sort()
            self._apply_sort(sort_key, not folders_first)
            self._refresh_sort_overlay_items()

    def _refresh_listing(self) -> None:
        self._file_list.clear()
        sort_key, folders_first = self._effective_sort()
        try:
            raw = [en for en in self._current.iterdir() if not en.name.startswith(".")]
            entries = _sort_entries(raw, sort_key, folders_first)
        except PermissionError:
            self._status_lbl.setText(self.tr("Cannot read this directory"))
            return

        self._pending_thumbs.clear()
        needs_thumb: list[tuple[str, str, int]] = []  # (uri, mime, row)

        for row, entry in enumerate(entries):
            if entry.is_dir():
                icon = qta.icon("fa5s.folder", color=FOLDER_CLR)
            elif is_image(entry):
                thumb = find_thumbnail(entry)
                if thumb:
                    icon = _make_thumb_icon(QPixmap(str(thumb)), self.devicePixelRatioF())
                else:
                    icon = qta.icon("fa5s.file-image", color=FILE_CLR)
                    mime, _ = mimetypes.guess_type(str(entry))
                    needs_thumb.append((entry.as_uri(), mime or "image/jpeg", row))
            else:
                icon = qta.icon("fa5s.file-alt", color=FILE_CLR)

            item = QListWidgetItem(icon, entry.name)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self._file_list.addItem(item)

        if needs_thumb and self._thumbnailer.available:
            uris = [u for u, _, _ in needs_thumb]
            mimes = [m for _, m, _ in needs_thumb]
            self._pending_thumbs = {u: r for u, _, r in needs_thumb}
            self._thumbnailer.request(uris, mimes)

        self._finalize_listing(lambda d: isinstance(d, Path) and d.name == self._focus_after)
        self._update_statusbar()

    def _apply_focus_after(self, predicate) -> None:
        if self._focus_after is None:
            return
        for row in range(self._file_list.count()):
            data = self._file_list.item(row).data(Qt.ItemDataRole.UserRole)
            if predicate(data):
                self._main_idx = row
                self._file_list.setCurrentRow(row)
                break
        self._focus_after = None

    def _finalize_listing(self, predicate) -> None:
        self._main_idx = 0
        if self._file_list.count() > 0:
            self._file_list.setCurrentRow(0)
        self._apply_focus_after(predicate)
        if self._focus != "main":
            self._file_list.clearSelection()

    def _add_placeholder_item(self, text: str) -> None:
        item = QListWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        item.setForeground(QColor(self._colors.text_caption))
        self._file_list.addItem(item)

    def _remove_media_widget(self) -> None:
        if self._stack.count() > 1:
            old = self._stack.widget(1)
            if isinstance(old, VideoMode):
                old.stop()
                old.hints_wanted_changed.disconnect(self._let_the_media_decide_on_hints)
            self._stack.removeWidget(old)
            old.deleteLater()

    def _begin_dlna_browse(self, loc: DlnaLocation, breadcrumb_text: str,
                           status_text: str) -> None:
        self._current = loc
        self._pending_thumbs.clear()
        self._breadcrumb.set_label(breadcrumb_text)
        self._refresh_nav_button_state()
        self._refresh_sidebar_style()
        self._file_list.clear()
        self._add_placeholder_item(self.tr("Loading..."))
        self._status_lbl.setText(status_text)

    def _on_thumbnails_ready(self, uris: list) -> None:
        for uri in uris:
            row = self._pending_thumbs.pop(uri, None)
            if row is None:
                continue
            item = self._file_list.item(row)
            if item is None:
                continue
            path: Path = item.data(Qt.ItemDataRole.UserRole)
            if path is None:
                continue
            thumb = find_thumbnail(path)
            if thumb:
                item.setIcon(_make_thumb_icon(QPixmap(str(thumb)), self.devicePixelRatioF()))

    def _refresh_nav_button_state(self) -> None:
        self._topbar_buttons[1].setEnabled(bool(self._history))
        self._topbar_buttons[2].setEnabled(bool(self._future))
        if self._current is _DLNA:
            up_ok = False
        elif isinstance(self._current, DlnaLocation):
            up_ok = True
        else:
            up_ok = self._current != Path("/")
        self._topbar_buttons[3].setEnabled(up_ok)

    def go_home(self) -> None:
        self._navigate(HOME)

    def go_back(self) -> None:
        if self._history:
            self._future.append(self._current)
            self._navigate(self._history.pop(), add_to_history=False)

    def go_forward(self) -> None:
        if self._future:
            self._history.append(self._current)
            self._navigate(self._future.pop(), add_to_history=False)

    def go_up(self) -> None:
        if self._current is _DLNA:
            return
        if isinstance(self._current, DlnaLocation):
            if self._current.parent is not None:
                self._focus_after = self._current.container_id
                self._navigate(self._current.parent)
            else:
                self._focus_after = self._current.server_name
                self._navigate(_DLNA)
            return
        parent = self._current.parent
        if parent != self._current:
            self._focus_after = self._current.name
            self._navigate(parent)

    def snapshot(self) -> dict:
        item = self._file_list.currentItem()
        row = self._file_list.currentRow()
        return {
            'pid': os.getpid(),
            'current_dir': str(self._current),
            'focused_entry': item.text() if item is not None else None,
            'focused_index': row,
            'focused_left': self._icon_left(row) if item is not None else None,
            'entries': self._file_list.count(),
            'zone': self._focus,
            'bookmark': self._sidebar_idx,
        }

    def shows(self, name: str) -> bool:
        return bool(self._file_list.findItems(name, Qt.MatchFlag.MatchExactly))

    def _activate_current_item(self) -> None:
        item = self._file_list.currentItem()
        if item is None:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if data is None:
            return
        if isinstance(data, Path):
            if data.is_dir():
                self._navigate(data)
            else:
                self._media_file_idx = self._main_idx
                self._open_media(data)
        elif isinstance(data, DlnaServer):
            self._enter_dlna_server(data)
        elif isinstance(data, DlnaLocation):
            self._navigate(data)
        elif isinstance(data, dlna_mod.DlnaEntry):
            self._media_file_idx = self._main_idx
            self._open_dlna_item(data)

    def _on_selection_changed(self, row: int) -> None:
        self._main_idx = max(0, row)
        self._update_statusbar()

    # ── Media viewer (embedded) ────────────────────────────────────────────

    def set_listener(self, listener) -> None:
        self._listener = listener

    def _open_media(self, path: Path) -> None:
        self._open_media_mode(_media_mode_for(path), path.name)

    def _open_dlna_item(self, entry) -> None:
        if not entry.resource_url:
            return
        mime = entry.mime_type
        if mime.startswith("image/"):
            mode = ImageMode(entry.resource_url)
        elif mime.startswith("video/"):
            mode = VideoMode(entry.resource_url)
        elif mime.startswith("audio/"):
            mode = VideoMode(entry.resource_url, is_audio=True,
                             thumbnail=entry.thumbnail_url or None)
        else:
            return
        self._open_media_mode(mode, entry.title)

    def _open_media_mode(self, mode, title: str = "") -> None:
        self._remove_media_widget()
        if self._listener:
            mode.set_listener(self._listener)
        self._media_mode = mode
        self._stack.addWidget(mode)
        self._stack.setCurrentIndex(1)
        if title:
            mode.show_title(title)
        if self._listener:
            self._listener.set_mode(MEDIA)
        if isinstance(mode, VideoMode):
            mode.hints_wanted_changed.connect(self._let_the_media_decide_on_hints)
            self._let_the_media_decide_on_hints(mode.wants_hints)
        else:
            self._let_the_media_decide_on_hints(True)
        self._refresh_hints()

    def _close_media(self) -> None:
        self._remove_media_widget()
        self._media_mode = None
        self._stack.setCurrentIndex(0)
        if self._listener:
            self._listener.set_mode(BROWSE)
        self.setFocus()
        self._let_the_media_decide_on_hints(True)
        self._refresh_hints()

    def _media_navigate(self, delta: int) -> None:
        idx = self._media_file_idx
        count = self._file_list.count()
        while True:
            idx += delta
            if not (0 <= idx < count):
                return
            item = self._file_list.item(idx)
            data = item.data(Qt.ItemDataRole.UserRole)
            if isinstance(data, Path) and not data.is_dir():
                self._media_file_idx = idx
                self._main_idx = idx
                self._file_list.setCurrentRow(idx)
                self._open_media(data)
                return
            if (isinstance(data, dlna_mod.DlnaEntry)
                    and not data.is_container and data.resource_url):
                self._media_file_idx = idx
                self._main_idx = idx
                self._file_list.setCurrentRow(idx)
                self._open_dlna_item(data)
                return

    # ── DLNA discovery ────────────────────────────────────────────────────

    def _browse_dlna(self, add_to_history: bool = True) -> None:
        if add_to_history and self._current is not _DLNA:
            self._history.append(self._current)
            self._future.clear()
        self._current = _DLNA
        self._dlna_browse_gen += 1
        self._pending_thumbs.clear()
        self._breadcrumb.set_label(
            QCoreApplication.translate("FileBrowser", "Network")
        )
        self._refresh_nav_button_state()
        self._refresh_sidebar_style()

        cached_servers, cache_time = _load_dlna_cache()
        cache_fresh = (time.time() - cache_time) < _DLNA_CACHE_TTL

        self._file_list.clear()
        if cached_servers:
            self._populate_dlna_server_list(cached_servers)
            if cache_fresh:
                return
            self._status_lbl.setText(self.tr("DLNA  ·  Refreshing…"))
        else:
            self._add_placeholder_item(self.tr("Searching for DLNA servers..."))
            self._status_lbl.setText(self.tr("Searching for DLNA servers..."))

        sig = _DlnaSignal()
        sig.results.connect(self._on_dlna_results)
        self._dlna_signal = sig
        threading.Thread(
            target=lambda: sig.results.emit(ssdp.discover()),
            daemon=True,
        ).start()

    def _populate_dlna_server_list(self, servers: list) -> None:
        if self._server_icon_sig is not None:
            self._server_icon_sig.ready.disconnect()
        sig = _ServerIconSignal()
        sig.ready.connect(self._on_server_icon)
        self._server_icon_sig = sig

        for row, server in enumerate(servers):
            icon = qta.icon("fa5s.server", color=self._colors.accent)
            item = QListWidgetItem(icon, server["name"])
            item.setData(Qt.ItemDataRole.UserRole,
                         DlnaServer(name=server["name"], location=server["location"]))
            self._file_list.addItem(item)
            if server.get("icon_url"):
                threading.Thread(
                    target=_run_server_icon,
                    args=(server["icon_url"], row, sig),
                    daemon=True,
                ).start()

        self._status_lbl.setText(self.tr("DLNA  ·  {n} server(s) found").format(n=len(servers)))
        self._finalize_listing(lambda d: isinstance(d, DlnaServer) and d.name == self._focus_after)

    def _on_server_icon(self, row: int, data: bytes) -> None:
        if self._current is not _DLNA or not data:
            return
        self._show_thumb(row, data)

    def _show_thumb(self, row: int, data: bytes) -> None:
        item = self._file_list.item(row)
        if item is None:
            return
        pix = QPixmap()
        if not pix.loadFromData(data):
            return
        item.setIcon(_make_thumb_icon(pix, self.devicePixelRatioF()))
        self._file_list.viewport().update()

    def _on_dlna_results(self, servers: list) -> None:
        if self._current is not _DLNA:
            return
        _save_dlna_cache(servers)
        self._file_list.clear()
        if not servers:
            self._add_placeholder_item(self.tr("No DLNA servers found on your network"))
            self._status_lbl.setText(self.tr("No DLNA servers found on your network"))
        else:
            self._populate_dlna_server_list(servers)

    def _enter_dlna_server(self, server: DlnaServer) -> None:
        self._history.append(self._current)
        self._future.clear()
        placeholder = DlnaLocation(
            server_name=server.name, control_url="", container_id="0", title="", parent=None,
        )
        self._begin_dlna_browse(placeholder, server.name, server.name)

        sig = _AsyncResult()
        sig.ready.connect(lambda result: self._on_dlna_container_ready(placeholder, result))
        self._async_sig = sig

        sort_criteria = self._dlna_sort_criteria()

        def _fetch():
            ctrl = dlna_mod.get_control_url(server.location)
            if not ctrl:
                sig.ready.emit(None)
                return
            placeholder.control_url = ctrl
            sig.ready.emit(dlna_mod.browse(ctrl, "0", sort_criteria))

        threading.Thread(target=_fetch, daemon=True).start()

    def _enter_dlna_container(self, loc: DlnaLocation, add_to_history: bool = True) -> None:
        if add_to_history and self._current is not loc:
            self._history.append(self._current)
            self._future.clear()
        self._begin_dlna_browse(loc, self._dlna_breadcrumb(loc), loc.title or loc.server_name)

        sig = _AsyncResult()
        sig.ready.connect(lambda result: self._on_dlna_container_ready(loc, result))
        self._async_sig = sig
        sort_criteria = self._dlna_sort_criteria()
        threading.Thread(
            target=lambda: sig.ready.emit(
                dlna_mod.browse(loc.control_url, loc.container_id, sort_criteria)
            ),
            daemon=True,
        ).start()

    def _on_dlna_container_ready(self, expected_loc: DlnaLocation, result) -> None:
        if self._current is not expected_loc:
            return
        self._file_list.clear()
        if result is None:
            self._add_placeholder_item(self.tr("Cannot connect to server"))
            self._status_lbl.setText(self.tr("Cannot connect to server"))
            return
        self._dlna_browse_gen += 1
        gen = self._dlna_browse_gen
        if self._dlna_thumb_sig is not None:
            self._dlna_thumb_sig.ready.disconnect()
        sig = _ThumbSignal()
        sig.ready.connect(self._on_dlna_thumb)
        self._dlna_thumb_sig = sig

        _, folders_first = self._dlna_sort
        entries: list = result
        if folders_first:
            entries = [e for e in entries if e.is_container] + \
                      [e for e in entries if not e.is_container]
        for row, entry in enumerate(entries):
            if entry.is_container:
                icon = qta.icon("fa5s.folder", color=FOLDER_CLR)
                child_loc = DlnaLocation(
                    server_name=expected_loc.server_name,
                    control_url=expected_loc.control_url,
                    container_id=entry.id,
                    title=entry.title,
                    parent=expected_loc,
                )
                item = QListWidgetItem(icon, entry.title)
                item.setData(Qt.ItemDataRole.UserRole, child_loc)
            else:
                item = QListWidgetItem(_dlna_file_icon(entry.mime_type), entry.title)
                item.setData(Qt.ItemDataRole.UserRole, entry)
            self._file_list.addItem(item)
            if entry.thumbnail_url:
                threading.Thread(
                    target=_run_dlna_thumb,
                    args=(entry.thumbnail_url, row, gen, sig),
                    daemon=True,
                ).start()

        self._finalize_listing(
            lambda d: isinstance(d, DlnaLocation) and d.container_id == self._focus_after
        )
        n = len(entries)
        self._status_lbl.setText(
            self.tr("DLNA  ·  {n} item(s)").format(n=n) if n else self.tr("Empty directory")
        )

    def _on_dlna_thumb(self, row: int, gen: int, data: bytes) -> None:
        if gen != self._dlna_browse_gen or not data:
            return
        self._show_thumb(row, data)

    @staticmethod
    def _dlna_breadcrumb(loc: DlnaLocation) -> str:
        parts: list[str] = []
        cur: DlnaLocation | None = loc
        while cur is not None:
            if cur.container_id != "0":
                parts.insert(0, cur.title)
            cur = cur.parent
        return " › ".join([loc.server_name] + parts)

    # ─────────────────────────────────────────────────────────────────────

    def _icon_cols(self) -> int:
        count = self._file_list.count()
        second_row_start = (
            row for row in range(1, count) if self._icon_left(row) <= self._icon_left(row - 1)
        )
        return next(second_row_start, max(1, count))

    def _icon_left(self, row: int) -> int:
        return self._file_list.visualItemRect(self._file_list.item(row)).left()

    def _update_statusbar(self) -> None:
        item = self._file_list.currentItem()
        if item is None:
            msg = self.tr("Empty directory") if self._file_list.count() == 0 else ""
            self._status_lbl.setText(msg)
            return

        data = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(data, Path):
            return
        path: Path = data

        try:
            st = path.stat()
            if path.is_dir():
                self._status_lbl.setText(
                    self.tr("Folder  ·  {name}").format(name=path.name)
                )
            else:
                mime, _ = mimetypes.guess_type(str(path))
                type_str = mime or self.tr("unknown type")
                size_str = human_size(st.st_size)
                mtime = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%d.%m.%Y  %H:%M")
                self._status_lbl.setText(
                    self.tr("File  ·  {name} ({type})  ·  {size}  ·  Modified: {mtime}").format(
                        name=path.name, type=type_str, size=size_str, mtime=mtime,
                    )
                )
        except OSError:
            self._status_lbl.setText(path.name)

    # ── Focus ─────────────────────────────────────────────────────────────────

    def _update_focus(self) -> None:
        self._refresh_topbar_style()
        self._refresh_sidebar_style()
        self._refresh_hints()

        if self._focus == "main":
            if self._file_list.count() > 0:
                self._file_list.setCurrentRow(
                    min(self._main_idx, self._file_list.count() - 1)
                )
        else:
            self._file_list.clearSelection()

    # ── Keyboard support (UInput → PyQt6) ──────────────────────────────────

    def _handle_key_sort_overlay(self, key: int) -> None:
        if key == Qt.Key.Key_Up:
            if self._sort_overlay_idx > 0:
                self._sort_overlay_idx -= 1
                self._refresh_sort_overlay_style()
                sound_player.play("cursor")
        elif key == Qt.Key.Key_Down:
            if self._sort_overlay_idx < len(self._sort_overlay_items) - 1:
                self._sort_overlay_idx += 1
                self._refresh_sort_overlay_style()
                sound_player.play("cursor")
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._activate_sort_overlay_item()
            sound_player.play("select")
        elif key in (Qt.Key.Key_Escape, Qt.Key.Key_Left):
            self._hide_sort_overlay()
            sound_player.play("cursor")

    def _handle_key_topbar(self, key: int) -> None:
        if key == Qt.Key.Key_Left:
            self._topbar_idx = (self._topbar_idx - 1) % len(self._topbar_buttons)
            self._update_focus()
            sound_player.play("cursor")
        elif key == Qt.Key.Key_Right:
            self._topbar_idx = (self._topbar_idx + 1) % len(self._topbar_buttons)
            self._update_focus()
            sound_player.play("cursor")
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._topbar_buttons[self._topbar_idx].click()
            sound_player.play("select")
        elif key in (Qt.Key.Key_Down, Qt.Key.Key_Escape):
            self._focus = "main"
            self._update_focus()
            sound_player.play("cursor")

    def _handle_key_sidebar(self, key: int) -> None:
        if key == Qt.Key.Key_Up:
            if self._sidebar_idx > 0:
                self._sidebar_idx -= 1
                self._update_focus()
                _, _, path = BOOKMARKS[self._sidebar_idx]
                self._navigate(path)
                sound_player.play("cursor")
            else:
                self._focus = "topbar"
                self._topbar_idx = 0
                self._update_focus()
                sound_player.play("cursor")
        elif key == Qt.Key.Key_Down:
            if self._sidebar_idx < len(self._sidebar_buttons) - 1:
                self._sidebar_idx += 1
                self._update_focus()
                _, _, path = BOOKMARKS[self._sidebar_idx]
                self._navigate(path)
                sound_player.play("cursor")
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Right):
            self._focus = "main"
            self._update_focus()
            sound_player.play("cursor")
        elif key in (Qt.Key.Key_Escape, Qt.Key.Key_U):
            self.go_up()
            sound_player.play("select")
        elif key == Qt.Key.Key_H:
            self.go_home()
            sound_player.play("select")
        elif key == Qt.Key.Key_Backspace:
            self.go_back()
            sound_player.play("select")
        elif key == Qt.Key.Key_F:
            self.go_forward()
            sound_player.play("select")

    def _handle_key_main(self, key: int) -> None:
        step = self._icon_cols() if self._icon_mode else 1
        if key == Qt.Key.Key_Up:
            if self._main_idx >= step:
                self._main_idx -= step
                self._file_list.setCurrentRow(self._main_idx)
                sound_player.play("cursor")
            else:
                self._focus = "topbar"
                self._topbar_idx = 0
                self._update_focus()
                sound_player.play("cursor")
        elif key == Qt.Key.Key_Down:
            if self._main_idx + step < self._file_list.count():
                self._main_idx += step
                self._file_list.setCurrentRow(self._main_idx)
                sound_player.play("cursor")
        elif key == Qt.Key.Key_Left:
            if self._icon_mode and self._main_idx > 0 and self._main_idx % step != 0:
                self._main_idx -= 1
                self._file_list.setCurrentRow(self._main_idx)
                sound_player.play("cursor")
            else:
                self._focus = "sidebar"
                self._update_focus()
                sound_player.play("cursor")
        elif key == Qt.Key.Key_Right:
            if self._icon_mode and self._main_idx < self._file_list.count() - 1:
                self._main_idx += 1
                self._file_list.setCurrentRow(self._main_idx)
                sound_player.play("cursor")
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._activate_current_item()
            sound_player.play("select")
        elif key == Qt.Key.Key_S:
            self._show_sort_overlay()
            sound_player.play("cursor")
        elif key in (Qt.Key.Key_Escape, Qt.Key.Key_U):
            self.go_up()
            sound_player.play("select")
        elif key == Qt.Key.Key_H:
            self.go_home()
            sound_player.play("select")
        elif key == Qt.Key.Key_Backspace:
            self.go_back()
            sound_player.play("select")
        elif key == Qt.Key.Key_F:
            self.go_forward()
            sound_player.play("select")

    def keyPressEvent(self, event: QKeyEvent) -> None:
        came_from_the_keyboard = event.spontaneous()
        if came_from_the_keyboard:
            self._hint_bar.keys_used()
        if self._stack.currentIndex() == 1:
            key = event.key()
            if self._media_mode and self._media_mode.handle_key(key):
                return
            if key == Qt.Key.Key_Escape:
                self._close_media()
            elif key in (Qt.Key.Key_PageDown, Qt.Key.Key_Down):
                self._media_navigate(+1)
            elif key in (Qt.Key.Key_PageUp, Qt.Key.Key_Up):
                self._media_navigate(-1)
            return

        key = event.key()
        if self._focus == "sort_overlay":
            self._handle_key_sort_overlay(key)
        elif self._focus == "topbar":
            self._handle_key_topbar(key)
        elif self._focus == "sidebar":
            self._handle_key_sidebar(key)
        elif self._focus == "main":
            self._handle_key_main(key)
        super().keyPressEvent(event)


# ── Entrypoint ─────────────────────────────────────────────────────────────

def main() -> None:
    app = QApplication(sys.argv)
    # Wayland takes the window's app_id from here; without it the window reports
    # "python3" and Kasual Desktop cannot tell its own app from a foreign one.
    app.setDesktopFileName(APP_ID)
    fa_icons.install_bundled_fontawesome5()
    wear_the_typeface_of_kasual_desktop(app)
    sound_player.init()

    locale_dir = str(Path(__file__).parent.parent / "locale")
    translator = QTranslator(app)
    if translator.load(QLocale.system(), "file_browser", "_", locale_dir, ".qm"):
        app.installTranslator(translator)

    window = FileBrowserWindow()
    show_fullscreen_where_kasual_is(window)

    if os.environ.get("KD_TEST_API") == "1" or not _is_packaged():
        import introspection
        # Parented to `app`: a service held only by a local name is collected, and the
        # bus keeps the name while the object path quietly disappears.
        introspection.publish(window, parent=app)

    window.set_listener(drive_with_the_pad(
        APP_ID, window,
        on_family=window.show_glyphs_for,
        on_pad_used=window.pad_used,
        on_kasual_desktop_in_front=window.step_aside_for_kasual_desktop,
    ))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
