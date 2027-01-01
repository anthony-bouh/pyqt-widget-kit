"""Ordinary Qt editors with shared validation feedback and wheel handling."""

from __future__ import annotations

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import Qt

from ..styles._roles import _repolish


def set_invalid(widget: QtWidgets.QWidget, invalid: bool) -> None:
    """Set the kit's validation state on a Qt field or custom host control."""
    if bool(widget.property("invalid")) == invalid:
        return
    widget.setProperty("invalid", invalid)
    _repolish(widget)


class _ValidationState:
    """Only mark the field. Validation and error messages belong to the form."""

    def isInvalid(self) -> bool:
        return bool(self.property("invalid"))

    def setInvalid(self, invalid: bool) -> None:
        """Show or clear an error border without changing the value or focus."""
        set_invalid(self, invalid)


class _WheelField(_ValidationState):
    _wheel_enabled = True
    _restore_wheel_focus = False

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)

    def isWheelEnabled(self) -> bool:
        return self._wheel_enabled

    def setWheelEnabled(self, enabled: bool) -> None:
        """Let the containing page scroll over this field, even when focused."""
        if self._wheel_enabled == enabled:
            return
        self._wheel_enabled = enabled
        if not enabled:
            self._restore_wheel_focus = self.focusPolicy() == Qt.FocusPolicy.WheelFocus
            if self._restore_wheel_focus:
                self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        elif self._restore_wheel_focus and self.focusPolicy() == Qt.FocusPolicy.StrongFocus:
            self.setFocusPolicy(Qt.FocusPolicy.WheelFocus)

    def wheelEvent(self, event: QtGui.QWheelEvent) -> None:
        if self._wheel_enabled or (isinstance(self, QtWidgets.QComboBox) and self.view().isVisible()):
            super().wheelEvent(event)
        else:
            event.ignore()


class _TextWidget:
    def __init__(self, text: str = "", parent: QtWidgets.QWidget | None = None) -> None:
        # Select the text overload explicitly, including for QPushButton subclasses.
        if not isinstance(text, str):
            raise TypeError("text must be a string. Use parent= for a parent widget.")
        super().__init__(text, parent)


class CheckBox(_TextWidget, QtWidgets.QCheckBox):
    """Checkable option with Qt's checked state and toggled signal."""


class LineEdit(_TextWidget, _ValidationState, QtWidgets.QLineEdit):
    """Single-line text input with optional error feedback."""


class TextEdit(_TextWidget, _ValidationState, QtWidgets.QTextEdit):
    """Rich text editor with optional error feedback."""


class PlainTextEdit(_TextWidget, _ValidationState, QtWidgets.QPlainTextEdit):
    """Plain text editor with optional error feedback."""


class SpinBox(_WheelField, QtWidgets.QSpinBox):
    """Integer input. Disable wheel changes when used on scrollable pages."""


class DoubleSpinBox(_WheelField, QtWidgets.QDoubleSpinBox):
    """Decimal input with the same wheel policy as SpinBox."""
