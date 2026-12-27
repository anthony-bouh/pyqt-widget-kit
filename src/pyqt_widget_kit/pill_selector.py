"""Pill selector widget - flow-layout pill picker with single/multi-selection.

Classes:
    FlowLayout      QLayout subclass that wraps items to the next line when the
                    available width is exhausted. Works like CSS ``flex-wrap``.

    PillButton      Checkable QPushButton representing one pill. Sets a
                    ``selected`` dynamic property so QSS rules can target it.

    PillSelector    Composite QWidget that holds a collection of PillButtons
                    arranged with FlowLayout.

Usage example::

    selector = PillSelector()
    selector.set_pills(["Python", "Qt", "PyQt6", "GUI"])
    selector.set_selection_mode("multi")          # or "single"
    selector.selectionChanged.connect(print)      # emits list[str]

    selector.set_selected_pills(["Qt", "PyQt6"])
    print(selector.selected_pills())              # ["Qt", "PyQt6"]
"""
from __future__ import annotations

from itertools import chain
from typing import Literal

from PyQt6.QtCore import QEvent, QRect, QSignalBlocker, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QFontMetrics
from PyQt6.QtWidgets import QLayout, QLayoutItem, QPushButton, QSizePolicy, QStyle, QWidget

from .theme import PILL_MARGIN, _layout_spacing

SelectionMode = Literal["single", "multi"]


def _refresh_style(widget: QWidget) -> None:
    """Unpolish and re-polish a widget's style, guarding against None."""
    style: QStyle | None = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)


class FlowLayout(QLayout):
    """
    A custom layout that arranges widgets horizontally and wraps them to the next line
    when there is not enough space.
    """

    def __init__(self, parent: QWidget | None = None, margin: int = 0, spacing: int = -1) -> None:
        super().__init__(parent)
        if parent is not None:
            self.setContentsMargins(margin, margin, margin, margin)
        self.setSpacing(spacing)
        self._items: list[QLayoutItem] = []

    def __del__(self) -> None:
        item = self.takeAt(0)
        while item:
            item = self.takeAt(0)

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


class _PillLayout(FlowLayout):
    """Wrap the visible prefix and reserve space for the expansion button."""

    limit: int | None = None
    expanded = False
    more: QPushButton | None = None

    def set_order(self, widgets: list[PillButton]) -> None:
        items = {item.widget(): item for item in self._items}
        self._items = [items[widget] for widget in widgets]

    def _rows(self, width: int, spacing: int):
        if self.limit is None:
            yield from super()._rows(width, spacing)
            return
        rows = super()._rows(width, spacing)
        count = 0
        for i, row in enumerate(rows, 1):
            count += len(row)
            if i == self.limit and count < self.count():
                # Keep the toggle on the same line after expansion, even when
                # hundreds of choices extend past the bottom of the viewport.
                label = "Show less" if self.expanded else f"+{self.count()} more"
                hint = self._more_size(label)
                used = sum(size.width() + spacing for _, size in row)
                displaced = []
                while row and used + hint.width() > width:
                    displaced.append(row.pop())
                    used -= displaced[-1][1].width() + spacing
                row.append((self.more, hint))
                yield row
                if self.expanded:
                    remaining = chain(reversed(displaced), chain.from_iterable(rows))
                    yield from self._wrap(remaining, width, spacing)
                return
            yield row

    def _more_size(self, text: str) -> QSize:
        hint = self.more.sizeHint()
        metrics = self.more.fontMetrics()
        hint.setWidth(hint.width() + metrics.horizontalAdvance(text) - metrics.horizontalAdvance(self.more.text()))
        return hint

    def _prepare_rows(self, rows) -> None:
        if self.more is None:
            return
        visible = {widget for row in rows for widget, _ in row}
        for item in self._items:
            button = item.widget()
            if button.isHidden() == (button in visible):
                button.setVisible(button in visible)
        show_more = self.more in visible
        if show_more:
            hidden_count = self.count() - len(visible) + 1
            label = "Show less" if self.expanded else f"+{hidden_count} more"
            if label != self.more.text():
                self.more.setText(label)
        if self.more.isHidden() == show_more:
            self.more.setVisible(show_more)


class PillButton(QPushButton):
    """
    A custom button representing a pill.
    Uses dynamic properties for QSS styling.
    """

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setProperty("selected", False)
        self.toggled.connect(self._sync_selection)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def set_selected(self, selected: bool) -> None:
        self.setChecked(selected)

    def sizeHint(self) -> QSize:
        # Qt measures QPushButton with its normal font even when :checked
        # paints a heavier label. Reserve the same width in both states.
        hint = super().sizeHint()
        font = self.font()
        font.setBold(True)
        extra = QFontMetrics(font).horizontalAdvance(self.text()) - self.fontMetrics().horizontalAdvance(self.text())
        hint.setWidth(hint.width() + max(0, extra) + 2)
        return hint

    def _sync_selection(self, selected: bool) -> None:
        self.setProperty("selected", selected)
        _refresh_style(self)


class PillSelector(QWidget):
    """
    A reusable PyQt6 widget for selecting pills from a list of suggestions.
    Supports single and multi-selection modes.
    """

    selectionChanged = pyqtSignal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._selection_mode: SelectionMode = "multi"
        self._pills: dict[str, PillButton] = {}
        self.setContentsMargins(*(PILL_MARGIN,) * 4)
        self._layout = _PillLayout(self, spacing=_layout_spacing())
        self.setLayout(self._layout)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange and hasattr(self, "_layout"):
            self._layout.setSpacing(_layout_spacing())
            self._refresh_layout_geometry()

    def setMaximumRows(self, rows: int | None) -> None:
        """Collapse long groups after this many rows. None shows every pill."""
        if rows is not None and (type(rows) is not int or rows < 1):
            raise ValueError("rows must be a positive integer or None")
        if rows is not None and self._layout.more is None:
            button = PillButton("Show less", self)
            button.setCheckable(False)
            button.setObjectName("morePills")
            button.hide()
            button.clicked.connect(self._toggle_expanded)
            self._layout.more = button
        self._layout.limit = rows
        self._layout.expanded = False
        self._refresh_layout_geometry()

    def isExpanded(self) -> bool:
        return self._layout.expanded

    def _toggle_expanded(self) -> None:
        self._layout.expanded = not self._layout.expanded
        self._refresh_layout_geometry()

    def set_selection_mode(self, mode: SelectionMode) -> None:
        """Sets the selection mode: 'single' or 'multi'."""
        if mode not in ("single", "multi"):
            raise ValueError("Mode must be 'single' or 'multi'")
        self._selection_mode = mode
        if mode == "single":
            selected = self.selected_pills()
            if len(selected) > 1:
                self.set_selected_pills([selected[0]])

    def add_pill(self, pill: str) -> None:
        """Adds a new pill to the selector."""
        if pill in self._pills:
            return

        self._append_pill(pill)
        self._refresh_layout_geometry()

    def _append_pill(self, pill: str) -> None:
        button = PillButton(pill)
        policy = button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        button.setSizePolicy(policy)
        button.toggled.connect(lambda checked, value=pill: self._on_pill_toggled(value, checked))
        self._pills[pill] = button
        self._layout.addWidget(button)

    def remove_pill(self, pill: str) -> None:
        """Removes a pill from the selector."""
        if pill in self._pills:
            btn = self._pills.pop(pill)
            self._layout.removeWidget(btn)
            btn.hide()
            btn.deleteLater()
            self._refresh_layout_geometry()
            self.selectionChanged.emit(self.selected_pills())

    def set_pills(self, pills: list[str]) -> None:
        """Replace suggestions and clear the selection."""
        self._replace_pills(pills, checked=False)
        self.selectionChanged.emit([])

    def _replace_pills(self, pills: list[str], *, checked: bool) -> None:
        ordered = dict.fromkeys(pills)
        with QSignalBlocker(self):
            for name in tuple(self._pills):
                if name not in ordered:
                    button = self._pills.pop(name)
                    button.hide()
                    button.deleteLater()
            for name in ordered:
                if name not in self._pills:
                    self._append_pill(name)
                self._pills[name].setChecked(checked)
            self._pills = {key: self._pills[key] for key in ordered}
            self._layout.set_order(list(self._pills.values()))
        if not pills:
            self._layout.expanded = False
        self._refresh_layout_geometry()

    def clear_all_pills(self) -> None:
        """Removes all pills from the widget."""
        if not self._pills:
            return
        while self._layout.count():
            item = self._layout.takeAt(self._layout.count() - 1)
            button = item.widget()
            button.hide()
            button.deleteLater()
        self._pills.clear()
        self._refresh_layout_geometry()
        self.selectionChanged.emit([])

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        margins = self.contentsMargins()
        layout_width = max(0, width - margins.left() - margins.right())
        return (
            self._layout.heightForWidth(layout_width)
            + margins.top()
            + margins.bottom()
        )

    def sizeHint(self) -> QSize:
        width = self.width() or self._layout.sizeHint().width()
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:
        return self._layout.minimumSize().grownBy(self.contentsMargins())

    def selected_pills(self) -> list[str]:
        """Returns a list of currently selected pills."""
        return [pill for pill, btn in self._pills.items() if btn.isChecked()]

    def set_selected_pills(self, pills: list[str]) -> None:
        """Sets the selection state for the given pills."""
        before = self.selected_pills()
        selected = set(pills[:1] if self._selection_mode == "single" else pills)
        with QSignalBlocker(self):
            for pill, btn in self._pills.items():
                btn.setChecked(pill in selected)
        after = self.selected_pills()
        if after != before:
            self.selectionChanged.emit(after)

    def clear_selection(self) -> None:
        """Deselects all pills."""
        self.set_selected_pills([])

    def _on_pill_toggled(self, pill: str, checked: bool) -> None:
        """Internal handler for pill button toggle events."""
        if checked and self._selection_mode == "single":
            with QSignalBlocker(self):
                for value, btn in self._pills.items():
                    if value != pill:
                        btn.setChecked(False)

        # A blocked signal still evaluates its arguments. Avoid a full scan
        # for every button toggled during a bulk or single-choice update.
        if not self.signalsBlocked():
            self.selectionChanged.emit(self.selected_pills())

    def _refresh_layout_geometry(self) -> None:
        self._layout.invalidate()
        self.updateGeometry()
