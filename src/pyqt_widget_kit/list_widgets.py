from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from PyQt6 import QtWidgets
from PyQt6.QtCore import QEvent, QPersistentModelIndex, Qt

from .buttons import IconButton


_ROW_BUTTON_STYLE = """
    QPushButton {
        padding: 1px;
        border: 1px solid transparent;
        border-radius: 3px;
        background: transparent;
    }
    QPushButton:hover, QPushButton:focus {
        border-color: palette(highlight);
    }
    QPushButton:pressed { background: palette(mid); }
"""


class _ListRow(QtWidgets.QWidget):
    """Keep row actions accessible by keyboard as well as on hover."""

    def __init__(self, editors: Sequence[QtWidgets.QWidget]) -> None:
        super().__init__()
        self.editors = list(editors)
        self.index = QPersistentModelIndex()
        self.setObjectName("itemWidget")
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(2, 3, 2, 3)
        layout.setSpacing(3)

        handle = IconButton("svg/grip-lines-horizontal.svg", "Reorder row", button_size=18, icon_size=10)
        handle.setObjectName("reorderButton")
        handle.setStyleSheet(_ROW_BUTTON_STYLE)
        handle.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        handle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(handle)

        fields = QtWidgets.QWidget()
        fields.setObjectName("widgets_container")
        field_layout = QtWidgets.QHBoxLayout(fields)
        field_layout.setContentsMargins(0, 0, 0, 0)
        field_layout.setSpacing(3)
        for editor in self.editors:
            field_layout.addWidget(editor)
        layout.addWidget(fields, 1)

        self.remove_button = IconButton("svg/trash.svg", "Remove row", button_size=20)
        self.remove_button.setObjectName("binButton")
        self.duplicate_button = IconButton("svg/duplicate.svg", "Duplicate row", button_size=20)
        self.duplicate_button.setObjectName("dupButton")
        self._actions = (self.remove_button, self.duplicate_button)
        for button in self._actions:
            button.setStyleSheet(_ROW_BUTTON_STYLE)
            button.setAccessibleName(button.toolTip())
            effect = QtWidgets.QGraphicsOpacityEffect(button)
            effect.setOpacity(0)
            button.setGraphicsEffect(effect)
            layout.addWidget(button)
        for widget in self.findChildren(QtWidgets.QWidget):
            widget.installEventFilter(self)

    def _show_actions(self, visible: bool) -> None:
        for button in self._actions:
            button.graphicsEffect().setOpacity(1 if visible else 0)

    def sizeHint(self):
        # A list stretches each row to the viewport. Only require horizontal
        # scrolling when the editors cannot shrink any further.
        hint = super().sizeHint()
        hint.setWidth(self.minimumSizeHint().width())
        return hint

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._show_actions(True)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._show_actions(self.focusWidget() is not None and self.focusWidget().hasFocus())

    def eventFilter(self, source, event) -> bool:
        if event.type() == QEvent.Type.FocusIn:
            self._show_actions(True)
        elif event.type() == QEvent.Type.FocusOut:
            self._show_actions(self.underMouse())
        return super().eventFilter(source, event)


class _RowListWidget(QtWidgets.QListWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(200, 30)
        self.setDragDropMode(self.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setSelectionMode(self.SelectionMode.SingleSelection)
        self.setResizeMode(self.ResizeMode.Adjust)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.itemHeight = 30

    def _insert_row(self, widget: _ListRow, row: int) -> None:
        item = QtWidgets.QListWidgetItem()
        widget.remove_button.clicked.connect(lambda: self.remove(item))
        widget.duplicate_button.clicked.connect(lambda: self.duplicate(item))
        self.insertItem(row if 0 < row < self.count() else self.count(), item)
        widget.index = QPersistentModelIndex(self.indexFromItem(item))
        self.setItemWidget(item, widget)
        item.setSizeHint(widget.sizeHint())

    def eventFilter(self, source, event) -> bool:
        # Qt installs this filter for each index widget. Fonts and styles may
        # change after insertion, so keep the item in sync with its layout.
        if isinstance(source, _ListRow) and event.type() == QEvent.Type.LayoutRequest:
            item = self.item(source.index.row())
            if item is not None and item.sizeHint() != source.sizeHint():
                item.setSizeHint(source.sizeHint())
        return super().eventFilter(source, event)

    def updateHeight(self) -> None:
        """Fit the current row heights, including the list frame."""
        height = sum(self.sizeHintForRow(i) for i in range(self.count()))
        self.setFixedHeight(max(self.itemHeight, height + 2 * self.frameWidth()))

    def remove(self, item: QtWidgets.QListWidgetItem) -> None:
        self.takeItem(self.row(item))


class EditableStringListWidget(_RowListWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMaximumHeight(200)

    def addRow(self, text: str = "", row: int = 0) -> None:
        """Add a string editor with reorder, remove and duplicate actions."""
        edit = QtWidgets.QLineEdit(text)
        edit.setObjectName("lineEdit")
        edit.setFrame(False)
        widget = _ListRow([edit])
        self._insert_row(widget, row)

    def duplicate(self, item: QtWidgets.QListWidgetItem) -> None:
        """Copy the selected editor immediately below the original."""
        if item is not None and (widget := self.itemWidget(item)) is not None:
            self.addRow(widget.editors[0].text(), self.row(item) + 1)

    def to_list(self) -> list[str]:
        return [
            widget.editors[0].text()
            for row in range(self.count())
            if (widget := self.itemWidget(self.item(row))) is not None
        ]


class DynamicRowListWidget(_RowListWidget):
    """A reorderable list of rows created by a factory returning fresh widgets.

    The factory order determines the field order in to_list() and from_list().
    """

    def __init__(self, widget_factory: Callable[[], list[QtWidgets.QWidget]], parent=None) -> None:
        super().__init__(parent)
        self.widget_factory = widget_factory

    def _make_row(self, values: Sequence) -> _ListRow:
        editors = self.widget_factory()
        if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
            raise TypeError("Expected a sequence of values per row")
        if len(values) != len(editors):
            raise ValueError(f"Expected {len(editors)} values per row, got {len(values)}")
        for widget, value in zip(editors, values):
            self._set_widget_value(widget, value)
        return _ListRow(editors)

    def addRow(self, row: int = 0) -> None:
        """Add a fresh row at the requested position, appending by default."""
        self._insert_row(_ListRow(self.widget_factory()), row)

    @staticmethod
    def _get_widget_value(widget: QtWidgets.QWidget):
        if isinstance(widget, QtWidgets.QComboBox):
            return widget.currentText()
        if isinstance(widget, QtWidgets.QCheckBox):
            return widget.isChecked()
        if isinstance(widget, (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox)):
            return widget.value()
        if hasattr(widget, "text"):
            return widget.text()
        if hasattr(widget, "value"):
            return widget.value()
        return str(widget)

    @staticmethod
    def _set_widget_value(widget: QtWidgets.QWidget, value) -> None:
        if isinstance(widget, QtWidgets.QComboBox):
            if isinstance(value, int):
                if not -1 <= value < widget.count():
                    raise ValueError(f"Unknown combo box index {value}")
                widget.setCurrentIndex(value)
            else:
                index = widget.findText(str(value))
                if index >= 0:
                    widget.setCurrentIndex(index)
                elif widget.isEditable():
                    widget.setEditText(str(value))
                elif not value:
                    widget.setCurrentIndex(-1)
                else:
                    raise ValueError(f"Unknown combo box value {value!r}")
        elif isinstance(widget, (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox)):
            number = float(value)
            if not math.isfinite(number) or not widget.minimum() <= number <= widget.maximum():
                raise ValueError(f"Spin box value out of range: {value!r}")
            if isinstance(widget, QtWidgets.QSpinBox):
                if not number.is_integer():
                    raise ValueError(f"Expected an integer, got {value!r}")
                widget.setValue(int(number))
            else:
                widget.setValue(number)
        elif isinstance(widget, QtWidgets.QCheckBox):
            widget.setChecked(bool(value))
        elif hasattr(widget, "setText"):
            widget.setText(str(value))
        elif hasattr(widget, "setValue"):
            widget.setValue(value)

    def _get_row_widgets(self, row_index: int) -> list[QtWidgets.QWidget]:
        item = self.item(row_index)
        row = self.itemWidget(item) if item is not None else None
        return row.editors if isinstance(row, _ListRow) else []

    def duplicate(self, item: QtWidgets.QListWidgetItem) -> None:
        """Copy the row with all its values immediately below the original."""
        if item is None or self.row(item) < 0:
            return
        index = self.row(item)
        values = [self._get_widget_value(w) for w in self._get_row_widgets(index)]
        self._insert_row(self._make_row(values), index + 1)

    def to_list(self) -> list[list]:
        """Return the values of each row in factory order."""
        return [
            [self._get_widget_value(widget) for widget in self._get_row_widgets(row)]
            for row in range(self.count())
        ]

    def set_row_values(self, row_index: int, values: list) -> None:
        """Set the supplied fields of one row in factory order."""
        for widget, value in zip(self._get_row_widgets(row_index), values):
            self._set_widget_value(widget, value)

    def from_list(self, data: list[list]) -> None:
        """Replace all rows only after the factory and every value have succeeded."""
        rows = [self._make_row(values) for values in data]
        self.clear()
        for row in rows:
            self._insert_row(row, self.count())
