"""A text-only date field with shorthand keyboard entry."""

import re

from PyQt6 import QtGui
from PyQt6.QtCore import QDate

from .inputs import LineEdit


def _formatted_date(text: str) -> str | None:
    """Return a display string, an empty string for a blank field, or None on error."""
    raw = text.strip()
    if not raw:
        return ""

    if match := re.fullmatch(r"(\d{1,2})\s*([./])\s*(\d{1,2})(?:\s*\2\s*(\d{2}|\d{4}))?", raw):
        day, _, month, year = match.groups()
    elif match := re.fullmatch(r"(?:(\d{2}|\d{4})\s*-\s*)?(\d{1,2})\s*-\s*(\d{1,2})", raw):
        year, month, day = match.groups()
    elif raw.isdecimal() and len(raw) in (4, 6, 8):
        day, month, year = raw[:2], raw[2:4], raw[4:]
    else:
        return None

    if not year:
        year = str(QDate.currentDate().year())
    elif len(year) == 2:
        year = "20" + year
    date = QDate(int(year), int(month), int(day))
    return date.toString("dd/MM/yyyy") if date.isValid() else None


class _DateValidator(QtGui.QValidator):
    def validate(self, text: str, pos: int) -> tuple[QtGui.QValidator.State, str, int]:
        # Leave shorthand editable. Qt calls fixup on Return or focus loss
        # before emitting returnPressed and editingFinished.
        state = self.State.Acceptable if text == _formatted_date(text) else self.State.Intermediate
        return state, text, pos

    def fixup(self, text: str) -> str:
        formatted = _formatted_date(text)
        if formatted is None:
            self.parent().setInvalid(True)
            return text
        return formatted


class DateLineEdit(LineEdit):
    """Edit a date as text and expand shorthand to DD/MM/YYYY on commit.

    Slashes and dots use day/month[/year]. Hyphens use [year-]month-day.
    Missing years use the current year. Two-digit years mean 2000 to 2099.
    Blank input is allowed. Invalid dates stay in the field for correction.
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if not self.placeholderText():
            self.setPlaceholderText(self.tr("DD/MM/YYYY"))
        self.setValidator(_DateValidator(self))
        self.textChanged.connect(self._clear_error)
        if self.text():
            self.setText(self.text())

    def setText(self, text: str) -> None:
        """Format programmatic input immediately, preserving invalid strings."""
        formatted = _formatted_date(text)
        self.setInvalid(formatted is None)
        super().setText(text if formatted is None else formatted)

    def isValid(self) -> bool:
        """Return whether the current text is blank or describes a real date."""
        return _formatted_date(self.text()) is not None

    def _clear_error(self) -> None:
        if self.isInvalid() and self.isValid():
            self.setInvalid(False)
