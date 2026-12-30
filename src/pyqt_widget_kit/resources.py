"""Helpers for resolving package resources such as icons and stylesheets."""

from __future__ import annotations

from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from string import Template

from PyQt6 import QtGui
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QIcon


def resource_path(path: str | Path) -> str:
    """Return a filesystem path for a bundled resource or local file.

    Existing absolute or relative paths are returned first. Package resources
    can be requested with paths such as ``svg/folder.svg`` or
    ``styles/widgets.qss``.
    """

    raw_path = Path(path)
    if raw_path.exists():
        return str(raw_path)

    normalized = str(path).replace("\\", "/")

    package_root = files(__package__)
    resource = package_root.joinpath(normalized)
    if resource.is_file():
        return str(resource)

    return str(raw_path)


@lru_cache(maxsize=256)
def _bundled_icon(path: str) -> QIcon:
    return QIcon(path)


def _source_icon(name: str) -> QIcon:
    """Share SVG engines for bundled assets. Local overrides can change on disk."""
    path = resource_path(name)
    if Path(path).is_relative_to(Path(__file__).parent / "svg"):
        return QIcon(_bundled_icon(path))
    return QIcon(path)


def _file_pixmap(
    source: QIcon, size: QSize, scale: float, mode: QIcon.Mode, state: QIcon.State, *, dark: bool,
) -> QtGui.QPixmap:
    """Lift colored file icons on dark surfaces, keeping the lettering transparent."""
    pixmap = source.pixmap(size, scale, mode, state)
    if dark and not pixmap.isNull():
        with QtGui.QPainter(pixmap) as painter:
            painter.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_SourceAtop)
            painter.fillRect(pixmap.rect(), QtGui.QColor(255, 255, 255, 96))
    return pixmap


def _tinted_pixmap(
    source: QIcon, size: QSize, color: QtGui.QColor, mode: QIcon.Mode = QIcon.Mode.Normal,
    state: QIcon.State = QIcon.State.Off, *, outline: bool = False,
) -> QtGui.QPixmap:
    """Tint an SVG at physical pixel size. An optional smaller mask cuts out its center."""
    key = (f"pyqt_widget_kit/{source.cacheKey()}/{size.width()}x{size.height()}"
           f"/{mode.value}/{state.value}/{color.rgba()}/{outline}")
    cached = QtGui.QPixmapCache.find(key)
    if cached is not None:
        return cached

    pixmap = source.pixmap(size, 1.0, QIcon.Mode.Normal, state)
    if pixmap.isNull():
        return pixmap

    with QtGui.QPainter(pixmap) as mask:
        mask.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_SourceIn)
        mask.fillRect(pixmap.rect(), color)
        if outline:
            inset = max(1, round(size.width() * 0.15))
            inner = pixmap.rect().adjusted(inset, inset, -inset, -inset)
            if inner.isValid():
                mask.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_DestinationOut)
                mask.drawPixmap(inner, source.pixmap(inner.size(), 1.0, QIcon.Mode.Normal, state))
    QtGui.QPixmapCache.insert(key, pixmap)
    return pixmap


def stylesheet_path(name: str = "widgets.qss") -> str:
    """Return the filesystem path for a bundled QSS stylesheet."""

    return resource_path(f"styles/{name}")


def _render_stylesheet(name: str, values: dict[str, str]) -> str:
    resource = files(__package__).joinpath("styles", name)
    if not resource.is_file():
        available = ", ".join(available_stylesheets()) or "none"
        raise FileNotFoundError(f"Unknown stylesheet {name!r}. Available stylesheets: {available}")
    return Template(resource.read_text(encoding="utf-8")).substitute(values)


def load_stylesheet(name: str = "widgets.qss") -> str:
    """Render a bundled stylesheet, resolving metrics and SVG paths."""
    return load_stylesheets(name)


def load_stylesheets(*names: str) -> str:
    """Read and join multiple bundled QSS stylesheets.

    With no names, only kit widgets are styled. Explicit names are applied
    in the supplied order.
    """
    from .theme import _style_values

    values = _style_values()
    return "\n\n".join(_render_stylesheet(name, values) for name in names or ("widgets.qss",))


def available_stylesheets() -> list[str]:
    """Return bundled QSS stylesheet names."""

    styles = files(__package__).joinpath("styles")
    if not styles.is_dir():
        return []
    return sorted(resource.name for resource in styles.iterdir() if resource.name.endswith(".qss"))
