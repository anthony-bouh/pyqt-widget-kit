"""Shared editing and validation for text fields with a canonical display."""

from __future__ import annotations

from typing import Generic, TypeVar, cast

from PyQt6 import QtGui, QtWidgets

from .inputs import LineEdit

_T = TypeVar("_T")


class _FormatValidator(QtGui.QValidator):
    def validate(self, text: str, pos: int) -> tuple[QtGui.QValidator.State, str, int]:
        # Qt calls fixup on Return or focus loss before emitting the native
        # completion signals. Keep every draft editable until then.
        parsed = self.parent()._parse(text)
        accepted = parsed is not None and text == parsed[0]
        return (self.State.Acceptable if accepted else self.State.Intermediate), text, pos

    def fixup(self, text: str) -> str:
        field = self.parent()
        parsed = field._parse(text)
        if parsed is None:
            field.setInvalid(True)
            return text
        return parsed[0]


class FormattedLineEdit(LineEdit, Generic[_T]):
    """Keep shorthand while editing, then format on Enter or focus loss.

    Override parseText() for a custom format. A blank field is valid and
    has no value. Invalid input stays visible and editable for correction.
    """

    _placeholder = ""

    def __init__(self, text: str = "", parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setPlaceholderText(self.tr(self._placeholder))
        self.setValidator(_FormatValidator(self))
        self.textChanged.connect(self._clear_error)
        if self.text():
            self.setText(self.text())

    def parseText(self, text: str) -> tuple[str, _T]:
        """Return display text and value for trimmed, nonempty input.

        Raise ValueError for invalid input. A formatted result must parse
        back to itself. The base implementation simply trims whitespace.
        """
        return text, cast(_T, text)

    def _parse(self, text: str) -> tuple[str, _T | None] | None:
        raw = text.strip()
        if not raw:
            return "", None
        try:
            formatted, value = self.parseText(raw)
        except (ValueError, ArithmeticError):
            return None
        if len(formatted) > self.maxLength():
            return None
        return formatted, value

    def setText(self, text: str) -> None:
        """Format programmatic input immediately, preserving invalid strings."""
        parsed = self._parse(text)
        self.setInvalid(parsed is None)
        super().setText(text if parsed is None else parsed[0])

    def isValid(self) -> bool:
        """Whether the current draft is blank or can be formatted."""
        return self._parse(self.text()) is not None

    def value(self) -> _T | None:
        """Return the parsed draft, or None for blank or invalid input."""
        parsed = self._parse(self.text())
        return None if parsed is None else parsed[1]

    def _clear_error(self) -> None:
        if self.isInvalid() and self.isValid():
            self.setInvalid(False)
