"""Typed form values for kit controls and their ordinary Qt counterparts."""

from __future__ import annotations

import math
from collections.abc import Sequence
from contextlib import nullcontext
from typing import Any, Literal

from PyQt6 import QtCore, QtWidgets

from .composite._input_frame import InputFrame
from .composite.list_widgets import LineEditListWidget
from .controls.combo_boxes import SearchableComboBox
from .composite.multi_select import MultiSelectComboBox
from .composite.pill_selector import PillSelector
from .controls.rating import StarRatingWidget
from .composite.sliders import FloatSlider, RangeSlider

Role = Literal["value", "data"]


def _change_signal(widget: QtWidgets.QWidget, role: Role) -> QtCore.pyqtBoundSignal:
    if role not in ("value", "data"):
        raise ValueError(f"Unknown value role {role!r}")
    if isinstance(widget, QtWidgets.QComboBox):
        return widget.currentIndexChanged if role == "data" else widget.currentTextChanged
    if role == "data":
        raise TypeError("role='data' requires a QComboBox")
    if isinstance(widget, (QtWidgets.QLineEdit, QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit, InputFrame)):
        return widget.textChanged
    if isinstance(widget, QtWidgets.QAbstractButton) and widget.isCheckable():
        return widget.toggled
    if isinstance(widget, (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox, QtWidgets.QAbstractSlider, FloatSlider)):
        return widget.valueChanged
    if isinstance(widget, (RangeSlider, LineEditListWidget)):
        return widget.valuesChanged
    if isinstance(widget, (PillSelector, MultiSelectComboBox)):
        return widget.selectionChanged
    raise TypeError(f"Unsupported value widget: {type(widget).__name__}")


def _read_value(widget: QtWidgets.QWidget, role: Role | None = None) -> Any:
    """The internal None role preserves the 4.0 dynamic-row wire format."""
    if isinstance(widget, LineEditListWidget):
        return widget.to_list()
    if isinstance(widget, RangeSlider):
        return widget.values()
    if isinstance(widget, MultiSelectComboBox):
        return widget.selectedItems()
    if isinstance(widget, QtWidgets.QComboBox):
        return widget.currentData() if role == "data" else widget.currentText()
    if isinstance(widget, QtWidgets.QCheckBox):
        return widget.isChecked()
    if isinstance(widget, (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox)):
        return widget.value()
    if role is not None:
        if isinstance(widget, QtWidgets.QAbstractButton):
            return widget.isChecked()
        if isinstance(widget, PillSelector):
            return widget.selected_pills()
        if isinstance(widget, (QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit)):
            return widget.toPlainText()
    if hasattr(widget, "text"):
        return widget.text()
    if hasattr(widget, "value"):
        return widget.value()
    return str(widget)


def _set_combo(widget: QtWidgets.QComboBox, value: Any, role: Role | None) -> None:
    if role == "data":
        index = widget.findData(value)
        # QVariant comparisons can equate 0, False and "0". Preserve Python IDs.
        if index < 0 or type(widget.itemData(index)) is not type(value):
            index = next((i for i in range(widget.count()) if _equal(widget.itemData(i), value)), -1)
        if index < 0:
            raise ValueError(f"Unknown combo box data {value!r}")
    elif role is None and isinstance(value, int):
        # Dynamic rows have always accepted an index as well as a label.
        if not -1 <= value < widget.count():
            raise ValueError(f"Unknown combo box index {value}")
        index = value
    elif isinstance(widget, SearchableComboBox) and widget.isSelectionOnly():
        label = str(value).strip()
        index = widget.findText(label, QtCore.Qt.MatchFlag.MatchFixedString) if label else widget.emptyIndex()
        if label and index < 0:
            raise ValueError(f"Unknown combo box value {value!r}")
    else:
        index = widget.findText(str(value))
        if index < 0:
            if widget.isEditable():
                widget.setEditText(str(value))
                return
            if value:
                raise ValueError(f"Unknown combo box value {value!r}")
    widget.setCurrentIndex(index)


def _write_value(widget: QtWidgets.QWidget, value: Any, role: Role | None = None) -> None:
    if isinstance(widget, LineEditListWidget):
        widget.from_list(value)
    elif isinstance(widget, RangeSlider):
        lower, upper = value
        if not widget.minimum() <= lower <= upper <= widget.maximum():
            raise ValueError(f"Invalid slider interval: {value!r}")
        widget.setValues(lower, upper)
    elif isinstance(widget, MultiSelectComboBox):
        if isinstance(value, str) or not isinstance(value, Sequence):
            raise TypeError("Expected a sequence of option labels")
        if not set(value).issubset(widget.items()):
            raise ValueError(f"Unknown option in {value!r}")
        widget.setSelectedItems(value)
    elif role is not None and isinstance(widget, PillSelector):
        if isinstance(value, str) or not isinstance(value, Sequence):
            raise TypeError("Expected a sequence of pill labels")
        widget.set_selected_pills(list(value))
    elif isinstance(widget, QtWidgets.QComboBox):
        _set_combo(widget, value, role)
    elif isinstance(widget, (QtWidgets.QSpinBox, QtWidgets.QDoubleSpinBox, FloatSlider, StarRatingWidget)):
        number = float(value)
        if not math.isfinite(number) or not widget.minimum() <= number <= widget.maximum():
            raise ValueError(f"Numeric value out of range: {value!r}")
        if isinstance(widget, (QtWidgets.QSpinBox, StarRatingWidget)):
            if not number.is_integer():
                raise ValueError(f"Expected an integer, got {value!r}")
            widget.setValue(int(number))
        else:
            widget.setValue(number)
    elif isinstance(widget, QtWidgets.QCheckBox) or (
        role is not None and isinstance(widget, QtWidgets.QAbstractButton)
    ):
        widget.setChecked(bool(value))
    elif role is not None and isinstance(widget, (QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit)):
        widget.setPlainText(str(value))
    elif hasattr(widget, "setText"):
        widget.setText(str(value))
    elif hasattr(widget, "setValue"):
        widget.setValue(value)


def _equal(left: Any, right: Any) -> bool:
    return type(left) is type(right) and left == right


class ValueAdapter(QtCore.QObject):
    """Read, write and observe one field. Obtain via value_adapter(widget)."""

    changed = QtCore.pyqtSignal(object)

    def __init__(self, widget: QtWidgets.QWidget, *, role: Role = "value") -> None:
        signal = _change_signal(widget, role)
        super().__init__(widget)
        self._role = role
        self._last = self.read()
        signal.connect(self._sync)

    def read(self) -> Any:
        """Return the field's current value, including any uncommitted text."""
        return _read_value(self.parent(), self._role)

    def write(self, value: Any, *, notify: bool = True) -> None:
        """Update the widget normally. notify=False mutes only this adapter."""
        if _equal(self.read(), value):
            return
        with nullcontext() if notify else QtCore.QSignalBlocker(self):
            _write_value(self.parent(), value, self._role)
            self._sync()

    def _sync(self) -> None:
        value = self.read()
        if not _equal(value, self._last):
            # A receiver may edit the list it gets without affecting future comparisons.
            self._last = value.copy() if isinstance(value, list) else value
            self.changed.emit(value)


def value_adapter(widget: QtWidgets.QWidget, *, role: Role = "value") -> ValueAdapter:
    """Return a widget-owned adapter. Use role='data' for combo box item IDs."""
    for child in widget.children():
        if isinstance(child, ValueAdapter) and child._role == role:
            return child
    return ValueAdapter(widget, role=role)
