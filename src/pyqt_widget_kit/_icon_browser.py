"""Browse the public SVG catalog and copy the current Python example."""

from __future__ import annotations

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from . import icons
from .controls import Button, ComboBox, LineEdit, SpinBox
from .design import Label
from .layouts import HBoxLayout, VBoxLayout


_CATEGORIES = ("Interface", "Color files", "Monochrome files")


def _category(name: str) -> str:
    if not name.startswith("file_"):
        return "Interface"
    return "Monochrome files" if name.endswith("_mono") else "Color files"


def _caption(name: str) -> str:
    if name.startswith("file_"):
        parts = name.split("_")
        return parts[1].upper() + (" · Mono" if len(parts) == 3 else "")
    words = name.split("_")
    words[0] = words[0].capitalize()
    return " ".join(word.upper() if word.lower() in ("ai", "usd") else word for word in words)


class _TileDelegate(QtWidgets.QStyledItemDelegate):
    """Render only visible SVGs, keeping the grid keyboard accessible."""

    def sizeHint(self, option, index):
        return self.parent().gridSize()

    def paint(self, painter, option, index):
        grid = self.parent()
        state = QtWidgets.QStyle.StateFlag
        selected = option.state & state.State_Selected
        rect = option.rect.adjusted(4, 4, -4, -4)
        painter.save()
        if selected or option.state & state.State_MouseOver:
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            background = option.palette.alternateBase().color()
            if selected:
                background = option.palette.highlight().color()
                painter.setPen(background)
                background.setAlpha(30)
            painter.setBrush(background)
            painter.drawRoundedRect(rect, 6, 6)
        edge = grid.iconSize().width()
        icon = icons.get(index.data(Qt.ItemDataRole.UserRole), color=grid.tint, size=edge)
        icon.paint(painter, rect.x() + (rect.width() - edge) // 2, rect.y() + 10, edge, edge)
        painter.setPen(option.palette.text().color())
        text = rect.adjusted(3, edge + 17, -3, 0)
        flags = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
        painter.drawText(text, flags, index.data())
        painter.restore()


class _IconGrid(QtWidgets.QListWidget):
    def __init__(self) -> None:
        super().__init__()
        self.tint: str | None = None
        self.setAccessibleName("Bundled icons")
        self.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
        self.setMovement(QtWidgets.QListView.Movement.Static)
        self.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
        self.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setItemDelegate(_TileDelegate(self))
        self.setMinimumHeight(170)

    def setEdge(self, edge: int) -> None:
        self.setIconSize(QtCore.QSize(edge, edge))
        self._size_cells()
        if self.currentItem():
            self.scrollToItem(self.currentItem())

    def _size_cells(self) -> None:
        metrics = self.fontMetrics()
        # QListView wraps the final column if it ends exactly on the right edge.
        width = max(1, self.viewport().width() - 1)
        minimum = max(120, metrics.horizontalAdvance("Commentaire") + 30)
        columns = max(1, width // minimum)
        size = QtCore.QSize(width // columns, self.iconSize().height() + 26 + 2 * metrics.lineSpacing())
        if size != self.gridSize():
            self.setGridSize(size)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._size_cells()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.count():
            with QtGui.QPainter(self.viewport()) as painter:
                painter.setPen(self.palette().placeholderText().color())
                painter.drawText(self.viewport().rect(), Qt.AlignmentFlag.AlignCenter, "No matching icons")


class IconBrowser(QtWidgets.QWidget):
    codeCopied = QtCore.pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        panel = VBoxLayout(self)
        panel.setContentsMargins(0, 0, 0, 0)
        tools = HBoxLayout()
        self.search = LineEdit()
        self.search.setAccessibleName("Search icons")
        self.search.setPlaceholderText("Search icons")
        self.search.setClearButtonEnabled(True)
        self.category = ComboBox()
        self.category.setAccessibleName("Icon category")
        self.category.addItems(["All icons", *_CATEGORIES])
        self._catalog = sorted(icons.names(), key=lambda name: _CATEGORIES.index(_category(name)))
        self.edge = SpinBox()
        self.edge.setAccessibleName("Icon size")
        self.edge.setRange(12, 64)
        self.edge.setSingleStep(4)
        self.edge.setSuffix(" px")
        self.edge.setValue(32)
        self.color = Button("Color…")
        self.color.setToolTip("Pick a custom icon color")
        self.reset = Button("Reset", variant="subtle")
        self.reset.setToolTip("Restore the default size and colors")
        tools.addWidget(self.search, 1)
        tools.addWidget(self.category)
        tools.addWidget(Label("Size"))
        tools.addWidget(self.edge)
        tools.addWidget(self.color)
        tools.addWidget(self.reset)
        panel.addLayout(tools)

        self.grid = _IconGrid()
        self.grid.setEdge(self.edge.value())
        panel.addWidget(self.grid, 1)
        footer = QtWidgets.QFrame()
        footer.setObjectName("card")
        row = HBoxLayout(footer)
        self.code = Label()
        self.code.setTextFormat(Qt.TextFormat.PlainText)
        self.code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.code.setFont(QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont))
        self.code.setMinimumHeight(2 * self.code.fontMetrics().height())
        self.count = Label(variant="caption")
        self.copy = Button("Copy code", variant="primary")
        row.addWidget(self.code, 1)
        row.addWidget(self.count)
        row.addWidget(self.copy)
        panel.addWidget(footer)

        self.search.textChanged.connect(self._filter)
        self.category.currentIndexChanged.connect(self._filter)
        self.edge.valueChanged.connect(self.grid.setEdge)
        self.edge.valueChanged.connect(self._update_code)
        self.grid.currentItemChanged.connect(self._update_code)
        self.color.clicked.connect(self._pick_color)
        self.reset.clicked.connect(self._reset)
        self.copy.clicked.connect(self._copy)
        self._filter()

    def _current(self) -> str:
        item = self.grid.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else ""

    def _filter(self) -> None:
        previous = self._current()
        query = self.search.text().strip().casefold().removeprefix("icons.").removesuffix("()").removesuffix(".svg")
        terms = query.replace("-", " ").replace("_", " ").split()
        category = self.category.currentText()
        selected = 0
        with QtCore.QSignalBlocker(self.grid):
            self.grid.clear()
            for name in self._catalog:
                if category != "All icons" and category != _category(name):
                    continue
                if not all(term in name for term in terms):
                    continue
                if name == previous:
                    selected = self.grid.count()
                item = QtWidgets.QListWidgetItem(_caption(name))
                item.setData(Qt.ItemDataRole.UserRole, name)
                item.setToolTip(f"icons.{name}()")
                self.grid.addItem(item)
            if self.grid.count():
                self.grid.setCurrentRow(selected)
        count = self.grid.count()
        self.count.setText(f"{count} icon" if count == 1 else f"{count} icons")
        self._update_code()

    def _pick_color(self) -> None:
        initial = QtGui.QColor(self.grid.tint) if self.grid.tint else self.palette().buttonText().color()
        color = QtWidgets.QColorDialog.getColor(initial, self, "Icon color")
        if color.isValid():
            self.grid.tint = color.name()
            swatch = QtGui.QPixmap(14, 14)
            swatch.fill(color)
            self.color.setIcon(QtGui.QIcon(swatch))
            self.color.setText(color.name())
            self.grid.viewport().update()
            self._update_code()

    def _reset(self) -> None:
        self.grid.tint = None
        self.color.setIcon(QtGui.QIcon())
        self.color.setText("Color…")
        self.edge.setValue(32)
        self.grid.viewport().update()
        self._update_code()

    def _update_code(self) -> None:
        name = self._current()
        self.reset.setEnabled(self.grid.tint is not None or self.edge.value() != 32)
        self.copy.setEnabled(bool(name))
        if name:
            color = f'color="{self.grid.tint}", ' if self.grid.tint else ""
            self.code.setText(f"from pyqt_widget_kit import icons\nicon = icons.{name}({color}size={self.edge.value()})")
        else:
            self.code.clear()

    def _copy(self) -> None:
        QtWidgets.QApplication.clipboard().setText(self.code.text())
        self.codeCopied.emit(f"icons.{self._current()}()")
