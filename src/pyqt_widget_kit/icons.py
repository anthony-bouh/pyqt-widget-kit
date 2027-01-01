"""Bundled SVGs as scalable, palette-aware QIcons. No artwork is read at import time."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PyQt6 import QtCore, QtGui
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QIcon

from ._options import _check_size
from .design.colors import _error_color
from ._resources import _bundled_icon, _file_pixmap, _tinted_pixmap


_SVG = Path(__file__).with_name("svg")


class _IconEngine(QtGui.QIconEngine):
    """Resolve the current app palette on every paint, even for an existing QAction."""

    def __init__(self, path: str, rgba: int | None, size: int | None) -> None:
        super().__init__()
        self.path = path
        self.rgba = rgba
        self.size = size

    def clone(self) -> _IconEngine:
        return _IconEngine(self.path, self.rgba, self.size)

    def availableSizes(self, mode=QIcon.Mode.Normal, state=QIcon.State.Off) -> list[QSize]:
        return [QSize(self.size, self.size)] if self.size else []

    def actualSize(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QSize:
        edge = min(size.width(), size.height())
        if self.size:
            edge = min(edge, self.size)
        return QSize(edge, edge)

    def _render(self, pixels: QSize, mode: QIcon.Mode, state: QIcon.State) -> QtGui.QPixmap:
        source = _bundled_icon(str(_SVG / f"{self.path}.svg"))
        palette = QtGui.QGuiApplication.palette()
        if mode == QIcon.Mode.Disabled:
            color = palette.color(QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.ButtonText)
        elif self.rgba is not None:
            color = QtGui.QColor.fromRgba(self.rgba)
        elif self.path.startswith("file-icons/color/"):
            return _file_pixmap(source, pixels, 1.0, mode, state, dark=palette.base().color().lightness() < 128)
        elif mode == QIcon.Mode.Selected:
            color = palette.highlightedText().color()
        elif self.path in ("trash", "diamond-exclamation"):
            color = QtGui.QColor(_error_color(palette))
        else:
            color = palette.buttonText().color()
        return _tinted_pixmap(source, pixels, color, mode, state)

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QtGui.QPixmap:
        return self._render(self.actualSize(size, mode, state), mode, state)

    def scaledPixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State, scale: float) -> QtGui.QPixmap:
        # Qt versions before 6.8 pass physical pixels to the engine.
        logical = size / scale if QtCore.QT_VERSION < 0x060800 else size
        return self._render(self.actualSize(logical, mode, state) * scale, mode, state)

    def paint(self, painter: QtGui.QPainter, rect: QtCore.QRect, mode: QIcon.Mode, state: QIcon.State) -> None:
        pixels = rect.size() * painter.device().devicePixelRatioF()
        painter.drawPixmap(rect, self._render(pixels, mode, state))


@lru_cache(maxsize=256)
def _icon(path: str, rgba: int | None, size: int | None) -> QIcon:
    return QIcon(_IconEngine(path, rgba, size))


@dataclass(frozen=True)
class _Icon:
    path: str

    def __call__(self, *, color: str | QtGui.QColor | None = None, size: int | None = None) -> QIcon:
        """Return a QIcon with an optional fixed color and maximum edge in logical pixels."""
        _check_size("Icon size", size)
        rgba = None
        if color is not None:
            if not isinstance(color, (str, QtGui.QColor)):
                raise TypeError("Icon color must be a string or QColor")
            tint = QtGui.QColor(color)
            if not tint.isValid():
                raise ValueError(f"Unknown icon color {color!r}")
            rgba = tint.rgba()
        # Give callers an implicitly shared copy so modifications stay local.
        return QIcon(_icon(self.path, rgba, size))


def _file_pair(extension: str) -> tuple[_Icon, _Icon]:
    return _Icon(f"file-icons/color/file-{extension}"), _Icon(f"file-icons/black/file-{extension}")


# Explicit names keep the callable signatures available to editors and type checkers.
add_folder = _Icon("add-folder")
ai_assistant = _Icon("ai-assistant")
analytics = _Icon("analytics")
arrow_small_down = _Icon("arrow-small-down")
arrow_small_left = _Icon("arrow-small-left")
arrow_small_right = _Icon("arrow-small-right")
arrow_small_up = _Icon("arrow-small-up")
auto_sync = _Icon("auto-sync")
badge_check = _Icon("badge-check")
bank = _Icon("bank")
bars_progress = _Icon("bars-progress")
building_shield = _Icon("building-shield")
calendar_day = _Icon("calendar-day")
check = _Icon("check")
chevron_down = _Icon("chevron-down")
chevron_up = _Icon("chevron-up")
clear = _Icon("clear")
comment = _Icon("comment")
commentaire_alt_check = _Icon("commentaire-alt-check")
comment_check = _Icon("comment-check")
comment_exclamation = _Icon("comment-exclamation")
comment_heart = _Icon("comment-heart")
comment_info = _Icon("comment-info")
comment_minus = _Icon("comment-minus")
comment_plus = _Icon("comment-plus")
confirmed_user = _Icon("confirmed-user")
cross_small = _Icon("cross-small")
diamond_exclamation = _Icon("diamond-exclamation")
discover = _Icon("discover")
disk = _Icon("disk")
dots = _Icon("dots")
dummy = _Icon("dummy")
duplicate = _Icon("duplicate")
edit = _Icon("edit")
euro = _Icon("euro")
exclamation = _Icon("exclamation")
filter = _Icon("filter")
fit_page = _Icon("fit-page")
folder = _Icon("folder")
folder_open = _Icon("folder-open")
global_research = _Icon("global-research")
grip_lines_horizontal = _Icon("grip-lines-horizontal")
grip_lines_vertical = _Icon("grip-lines-vertical")
key = _Icon("key")
letter_case = _Icon("letter-case")
lightbulb_on = _Icon("lightbulb-on")
mail = _Icon("mail")
microchip_ai = _Icon("microchip-ai")
minus_small = _Icon("minus-small")
money_check_edit_alt = _Icon("money-check-edit-alt")
multiple_alt = _Icon("multiple-alt")
network = _Icon("network")
page_image = _Icon("page-image")
pause = _Icon("pause")
play = _Icon("play")
plus_small = _Icon("plus-small")
poll_h = _Icon("poll-h")
priority_arrows = _Icon("priority-arrows")
refresh = _Icon("refresh")
regex = _Icon("regex")
result_folder = _Icon("result-folder")
rotate_right = _Icon("rotate-right")
search = _Icon("search")
search_alt = _Icon("search-alt")
settings = _Icon("settings")
shield_interrogation = _Icon("shield-interrogation")
square_crosshair = _Icon("square-crosshair")
square_dashed_circle_minus = _Icon("square-dashed-circle-minus")
square_dashed_circle_plus = _Icon("square-dashed-circle-plus")
star = _Icon("star")
stop = _Icon("stop")
sync = _Icon("sync")
text = _Icon("text")
toggle_off = _Icon("toggle-off")
toggle_on = _Icon("toggle-on")
transaction_euro = _Icon("transaction-euro")
trash = _Icon("trash")
usd_circle = _Icon("usd-circle")
virtual_assistant = _Icon("virtual-assistant")
zoom_in = _Icon("zoom-in")
zoom_out = _Icon("zoom-out")

file_css, file_css_mono = _file_pair("css")
file_csv, file_csv_mono = _file_pair("csv")
file_db, file_db_mono = _file_pair("db")
file_db2, file_db2_mono = _file_pair("db2")
file_db3, file_db3_mono = _file_pair("db3")
file_doc, file_doc_mono = _file_pair("doc")
file_docx, file_docx_mono = _file_pair("docx")
file_exe, file_exe_mono = _file_pair("exe")
file_gif, file_gif_mono = _file_pair("gif")
file_git, file_git_mono = _file_pair("git")
file_h5, file_h5_mono = _file_pair("h5")
file_htm, file_htm_mono = _file_pair("htm")
file_html, file_html_mono = _file_pair("html")
file_iso, file_iso_mono = _file_pair("iso")
file_jpeg, file_jpeg_mono = _file_pair("jpeg")
file_jpg, file_jpg_mono = _file_pair("jpg")
file_mpg, file_mpg_mono = _file_pair("mpg")
file_pdf, file_pdf_mono = _file_pair("pdf")
file_php, file_php_mono = _file_pair("php")
file_png, file_png_mono = _file_pair("png")
file_ppt, file_ppt_mono = _file_pair("ppt")
file_pptx, file_pptx_mono = _file_pair("pptx")
file_py, file_py_mono = _file_pair("py")
file_rar, file_rar_mono = _file_pair("rar")
file_s2db, file_s2db_mono = _file_pair("s2db")
file_s3db, file_s3db_mono = _file_pair("s3db")
file_sl2, file_sl2_mono = _file_pair("sl2")
file_sl3, file_sl3_mono = _file_pair("sl3")
file_sql, file_sql_mono = _file_pair("sql")
file_sqlite, file_sqlite_mono = _file_pair("sqlite")
file_sqlite2, file_sqlite2_mono = _file_pair("sqlite2")
file_sqlite3, file_sqlite3_mono = _file_pair("sqlite3")
file_sqlitedb, file_sqlitedb_mono = _file_pair("sqlitedb")
file_tex, file_tex_mono = _file_pair("tex")
file_txt, file_txt_mono = _file_pair("txt")
file_unknown, file_unknown_mono = _file_pair("unknown")
file_wav, file_wav_mono = _file_pair("wav")
file_xls, file_xls_mono = _file_pair("xls")
file_xlsx, file_xlsx_mono = _file_pair("xlsx")
file_zip, file_zip_mono = _file_pair("zip")


_ICONS = {key: value for key, value in globals().items() if isinstance(value, _Icon)}
__all__ = ["get", "names", *_ICONS]


def names() -> tuple[str, ...]:
    """List the public icon names without opening any SVGs."""
    return tuple(sorted(_ICONS))


def get(name: str, *, color: str | QtGui.QColor | None = None, size: int | None = None) -> QIcon:
    """Look up a named icon, for example get("folder_open") or get("file_csv")."""
    try:
        factory = _ICONS[name]
    except KeyError:
        raise ValueError(f"Unknown icon {name!r}. Use icons.names() to list available icons.") from None
    return factory(color=color, size=size)
