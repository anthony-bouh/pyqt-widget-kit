"""Text-only date, clock time and elapsed time fields."""

from __future__ import annotations

import re
from datetime import date, time
from decimal import Decimal

from .formatted_line_edit import FormattedLineEdit


class DateLineEdit(FormattedLineEdit[date]):
    """Expand day/month[/year] or [year-]month-day to DD/MM/YYYY.

    Missing years use the current year. Two-digit years mean 2000 to 2099.
    Dot separators and compact DDMM, DDMMYY and DDMMYYYY are also accepted.
    """

    _placeholder = "DD/MM/YYYY"

    def parseText(self, text: str) -> tuple[str, date]:
        if match := re.fullmatch(r"(\d{1,2})\s*([./])\s*(\d{1,2})(?:\s*\2\s*(\d{2}|\d{4}))?", text):
            day, _, month, year = match.groups()
        elif match := re.fullmatch(r"(?:(\d{2}|\d{4})\s*-\s*)?(\d{1,2})\s*-\s*(\d{1,2})", text):
            year, month, day = match.groups()
        elif text.isdecimal() and len(text) in (4, 6, 8):
            day, month, year = text[:2], text[2:4], text[4:]
        else:
            raise ValueError("Expected a date")

        if not year:
            year = str(date.today().year)
        elif len(year) == 2:
            year = "20" + year
        value = date(int(year), int(month), int(day))
        return f"{value.day:02}/{value.month:02}/{value.year:04}", value


class TimeLineEdit(FormattedLineEdit[time]):
    """Expand a 24-hour clock time such as 9, 930, 9:5 or 143025 to HH:MM:SS."""

    _placeholder = "HH:MM:SS"

    def parseText(self, text: str) -> tuple[str, time]:
        if text.isdecimal() and len(text) <= 6:
            # Compact input always has two digits per component after the hour.
            digits = text.zfill(len(text) + len(text) % 2).ljust(6, "0")
            hour, minute, second = digits[:2], digits[2:4], digits[4:]
        elif match := re.fullmatch(r"(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?", text):
            hour, minute, second = match.groups("0")
        else:
            raise ValueError("Expected a clock time")
        value = time(int(hour), int(minute), int(second))
        return value.isoformat(), value


_DURATION_PART = re.compile(r"(\d{1,12}(?:\.\d{1,9})?)\s*(ms|min|h|m|s)?\s*")
_MILLISECONDS = {"h": 3_600_000, "min": 60_000, "m": 60_000, "s": 1000, "ms": 1}


def _duration_ms(text: str) -> Decimal:
    """Parse elapsed time, keeping fractional seconds exact until display."""
    text = text.lower().replace(",", ".")
    if match := re.fullmatch(r"(\d{1,12}):([0-5]?\d)(?::([0-5]?\d(?:\.\d{1,3})?))?", text):
        hours, minutes, seconds = match.groups("0")
        return (int(hours) * 3600 + int(minutes) * 60 + Decimal(seconds)) * 1000

    total = Decimal(0)
    position = 0
    previous = None
    while position < len(text):
        part = _DURATION_PART.match(text, position)
        if not part:
            raise ValueError("Expected a duration")
        number, unit = part.groups()
        if not unit:
            # Bare numbers are seconds. After an hour or minute suffix,
            # the last number names the next smaller unit, as in 1h30.
            unit = {None: "s", "h": "m", "m": "s", "min": "s"}.get(previous)
            if not unit or part.end() != len(text):
                raise ValueError("Missing duration unit")
        if previous and _MILLISECONDS[unit] >= _MILLISECONDS[previous]:
            raise ValueError("Duration units must be in descending order")
        total += Decimal(number) * _MILLISECONDS[unit]
        previous = unit
        position = part.end()
    return total


class DurationLineEdit(FormattedLineEdit[float]):
    """Format an elapsed duration as HH:MM:SS[.fff] and return seconds."""

    _placeholder = "1h30 or 90s"

    def parseText(self, text: str) -> tuple[str, float]:
        total = _duration_ms(text)
        if total != int(total) or total >= 10**12 * 3_600_000:
            raise ValueError("Expected a duration with millisecond precision")
        seconds, millis = divmod(int(total), 1000)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        display = f"{hours:02}:{minutes:02}:{seconds:02}"
        if millis:
            display += f".{millis:03}"
        return display, float(total / 1000)
