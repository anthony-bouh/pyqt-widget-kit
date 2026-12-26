from __future__ import annotations

from pathlib import Path

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QIcon

from .resources import resource_path

DEFAULT_ICON_BUTTON_SIZE = 22
DEFAULT_ICON_SIZE = 14


class _SymbolicIconEngine(QtGui.QIconEngine):
    """Render a monochrome SVG at the requested scale using the current palette."""

    def __init__(self, source: QIcon, palette: QtGui.QPalette, *, destructive: bool) -> None:
        super().__init__()
        self.source = source
        self.palette = palette
        self.destructive = destructive

    def clone(self) -> _SymbolicIconEngine:
        return _SymbolicIconEngine(self.source, self.palette, destructive=self.destructive)

    def paint(self, painter: QtGui.QPainter, rect: QtCore.QRect, mode: QIcon.Mode, state: QIcon.State) -> None:
        size = rect.size() * painter.device().devicePixelRatioF()
        painter.drawPixmap(rect, self.pixmap(size, mode, state))

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QtGui.QPixmap:
        # QIconEngine already receives the requested pixel dimensions. Asking
        # the source icon to use the screen scale again would enlarge the mask.
        pixmap = self.source.pixmap(size, 1.0, QIcon.Mode.Normal, state)
        if pixmap.isNull():
            return pixmap

        group = QtGui.QPalette.ColorGroup
        disabled = mode == QIcon.Mode.Disabled
        color = self.palette.color(group.Disabled if disabled else group.Active, QtGui.QPalette.ColorRole.ButtonText)
        if self.destructive and not disabled:
            color = QtGui.QColor("#ff7373" if color.lightness() > 128 else "#c62828")

        with QtGui.QPainter(pixmap) as mask:
            mask.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_SourceIn)
            mask.fillRect(pixmap.rect(), color)
        return pixmap


class IconButton(QtWidgets.QPushButton):
    def __init__(
        self,
        icon: str,
        tooltip: str = "",
        *args,
        button_size: int | None = DEFAULT_ICON_BUTTON_SIZE,
        icon_size: int = DEFAULT_ICON_SIZE,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._icon_palette = self.palette()
        self._set_button_icon(icon)
        self.setIconSize(QSize(icon_size, icon_size))
        if button_size is not None:
            self.setFixedSize(button_size, button_size)
        if tooltip:
            self.setToolTip(tooltip)

    def _set_button_icon(self, path: str) -> None:
        """Tint the kit's interface icons and leave custom and file-type icons as supplied."""
        source = QIcon(resource_path(path))
        name = Path(path)
        if name.parent == Path("svg") and name.suffix == ".svg":
            if source.isNull():
                source = QIcon(resource_path("svg/dummy.svg"))
            source = QIcon(_SymbolicIconEngine(source, self._icon_palette, destructive=name.name == "trash.svg"))
        self.setIcon(source)

    def changeEvent(self, event: QtCore.QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QtCore.QEvent.Type.PaletteChange and hasattr(self, "_icon_palette"):
            # Keep the palette shared with the icon engine, without retaining the widget.
            self._icon_palette.swap(self.palette())


class IconMenuButton(IconButton):
    def __init__(self, menu: QtWidgets.QMenu, tooltip: str = "", *args, **kwargs) -> None:
        super().__init__("svg/dots.svg", tooltip, *args, **kwargs)
        self.setMenu(menu)


class UpDownButton(IconButton):
    """A toggle button that switches between up and down states with corresponding icons and tooltips."""
    switch = QtCore.pyqtSignal(bool)  # Emitted with True for down, False for up
    
    def __init__(self, *args, **kwargs) -> None:
        super().__init__("svg/arrow-small-up.svg", "Up", *args, **kwargs)
        self.setCheckable(True)
        self.setChecked(False)
        self.toggled.connect(self._on_toggled)
        
    def _on_toggled(self, checked: bool) -> None:
        self._set_button_icon("svg/arrow-small-down.svg" if checked else "svg/arrow-small-up.svg")
        self.setToolTip('Down' if checked else 'Up')
        self.switch.emit(checked)


class RightLeftButton(IconButton):
    """A toggle button that switches between right and left states with corresponding icons and tooltips."""
    switch = QtCore.pyqtSignal(bool)  # Emitted with True for left, False for right

    def __init__(self, *args, **kwargs) -> None:
        super().__init__("svg/arrow-small-right.svg", "Right", *args, **kwargs)
        self.setCheckable(True)
        self.setChecked(False)
        self.toggled.connect(self._on_toggled)

    def _on_toggled(self, checked: bool) -> None:
        self._set_button_icon("svg/arrow-small-left.svg" if checked else "svg/arrow-small-right.svg")
        self.setToolTip('Left' if checked else 'Right')
        self.switch.emit(checked)
