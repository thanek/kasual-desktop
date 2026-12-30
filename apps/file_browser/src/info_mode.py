"""INFO mode — file info card for unsupported file types."""

import datetime
import mimetypes
from pathlib import Path

import qtawesome as qta
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

from file_size import human_size
from kasual_kit.app_colors import kasual_desktop_colors
from kasual_kit.corners import kasual_desktop_corners

_ICON = 128
_DETAILS_FONT = 20


def _mime_icon(mime: str) -> str:
    if not mime:
        return "fa5s.file"
    if mime.startswith("video/"):
        return "fa5s.film"
    if mime.startswith("audio/"):
        return "fa5s.headphones"
    if mime.startswith("text/"):
        return "fa5s.file-alt"
    if mime == "application/pdf":
        return "fa5s.file-pdf"
    if any(mime == m for m in (
        "application/zip", "application/x-tar", "application/gzip",
        "application/x-7z-compressed", "application/x-rar-compressed",
    )):
        return "fa5s.file-archive"
    return "fa5s.file"


class InfoMode(QWidget):
    def __init__(self, path: Path):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        colors = kasual_desktop_colors()
        self.setObjectName("infomode")
        self.setStyleSheet(f"#infomode {{ background-color: {colors.backdrop}; }}")

        mime, _ = mimetypes.guess_type(str(path))
        stat = path.stat()
        mtime = datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.setSpacing(20)

        icon_lbl = QLabel()
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setPixmap(qta.icon(_mime_icon(mime or ""), color=colors.accent).pixmap(_ICON, _ICON))

        name_lbl = QLabel(path.name)
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_lbl.setStyleSheet(f"color: {colors.text}; font-size: 28px; font-weight: bold;")
        name_lbl.setWordWrap(True)

        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(680)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(40, 32, 40, 32)
        card_layout.setSpacing(10)

        for label, value in (
            (self.tr("Type:"), mime or self.tr("unknown")),
            (self.tr("Size:"), human_size(stat.st_size)),
            (self.tr("Modified:"), mtime),
        ):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            lbl = QLabel(label)
            lbl.setFixedWidth(200)
            lbl.setStyleSheet(f"color: {colors.text_caption}; font-size: {_DETAILS_FONT}px;")
            val = QLabel(value)
            val.setStyleSheet(f"color: {colors.text_soft}; font-size: {_DETAILS_FONT}px;")
            val.setWordWrap(True)
            row_layout.addWidget(lbl)
            row_layout.addWidget(val, 1)
            card_layout.addWidget(row)

        card.setStyleSheet(
            f"#card {{ background-color: {colors.card_solid}; border: {colors.card_border};"
            f" border-radius: {kasual_desktop_corners().card(card.sizeHint().height())}px; }}")

        hint_lbl = QLabel(self.tr("File type is not supported"))
        hint_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint_lbl.setStyleSheet(f"color: {colors.text_caption}; font-size: {_DETAILS_FONT}px; font-style: italic;")

        outer.addWidget(icon_lbl)
        outer.addWidget(name_lbl)
        outer.addWidget(card, 0, Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(hint_lbl)

    def handle_key(self, key: int) -> bool:
        return False

    def set_listener(self, listener) -> None:
        pass

    def show_title(self, name: str) -> None:
        pass
