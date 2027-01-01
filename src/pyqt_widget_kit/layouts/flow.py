"""A wrapping layout for Qt widgets."""
from __future__ import annotations

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtWidgets import QLayout, QLayoutItem, QStyle, QWidget

from ..design.density import _layout_spacing, _metrics_changed


class FlowLayout(QLayout):
    """
    A custom layout that arranges widgets horizontally and wraps them to the next line
    when there is not enough space.
    """

    def __init__(self, parent: QWidget | None = None, *, margin: int = 0, spacing: int | None = None) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        if parent is not None:
            self.setContentsMargins(margin, margin, margin, margin)
        self._auto_spacing = spacing is None
        super().setSpacing(_layout_spacing() if spacing is None else spacing)
        _metrics_changed().connect(self._update_spacing)

    def setSpacing(self, spacing: int) -> None:
        self._auto_spacing = False
        super().setSpacing(spacing)

    def _update_spacing(self) -> None:
        if self._auto_spacing:
            super().setSpacing(_layout_spacing())
            self.invalidate()

    def __del__(self) -> None:
        # A rejected constructor call can leave a partially initialized layout.
        if "_items" in vars(self):
            self._items.clear()

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), apply_geometry=False)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, apply_geometry=True)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())

        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def _rows(self, width: int, spacing: int):
        items = ((item.widget() or item, item.sizeHint()) for item in self._items if not item.isEmpty())
        yield from self._wrap(items, width, spacing)

    @staticmethod
    def _wrap(items, width: int, spacing: int):
        row = []
        used = 0
        for widget, hint in items:
            if row and used + hint.width() > width:
                yield row
                row, used = [], 0
            row.append((widget, hint))
            used += hint.width() + spacing
        if row:
            yield row

    def _do_layout(self, rect: QRect, apply_geometry: bool) -> int:
        parent = self.parentWidget()
        rtl = parent is not None and parent.isRightToLeft()
        spacing = self.spacing()
        horizontal = vertical = spacing
        if spacing < 0 and parent is not None:
            horizontal = parent.style().pixelMetric(QStyle.PixelMetric.PM_LayoutHorizontalSpacing, None, parent)
            vertical = parent.style().pixelMetric(QStyle.PixelMetric.PM_LayoutVerticalSpacing, None, parent)
        horizontal = max(0, horizontal)
        margins = self.contentsMargins()
        rect = rect.marginsRemoved(margins)
        y = rect.top()
        rows = list(self._rows(rect.width(), horizontal))
        if apply_geometry:
            self._prepare_rows(rows)
        for row in rows:
            if y != rect.top():
                y += max(0, vertical)
            x = rect.left()
            height = max(size.height() for _, size in row)
            if apply_geometry:
                for widget, size in row:
                    area = QRect(x, y + (height - size.height()) // 2, size.width(), size.height())
                    if rtl:
                        area = QStyle.visualRect(Qt.LayoutDirection.RightToLeft, rect, area)
                    widget.setGeometry(area)
                    x += size.width() + horizontal
            y += height
        return y - rect.top() + margins.top() + margins.bottom()

    def _prepare_rows(self, rows) -> None:
        """Update any controls that depend on the final wrapping."""
