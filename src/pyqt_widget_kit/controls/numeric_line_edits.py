"""Calculator, measurement, integer range and vector inputs."""

from __future__ import annotations

import ast
import math
import operator
import re
from decimal import Decimal

from PyQt6 import QtWidgets

from .formatted_line_edit import FormattedLineEdit


def _finite(number: float) -> float:
    if not math.isfinite(number):
        raise ValueError("Expected a finite number")
    return number


def _number_text(number: float) -> str:
    return str(number).removesuffix(".0") if number else "0"


_OPERATIONS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: math.pow,
}
_FUNCTIONS = {"sqrt": math.sqrt, "abs": abs}
_CONSTANTS = {"pi": math.pi, "e": math.e}


def _calculate(node: ast.expr) -> float:
    """Interpret only the calculator grammar. Use floats even for powers."""
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return _finite(float(node.value))
    if isinstance(node, ast.Name) and node.id in _CONSTANTS:
        return _CONSTANTS[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        operand = _calculate(node.operand)
        return -operand if isinstance(node.op, ast.USub) else operand
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATIONS:
        return _finite(_OPERATIONS[type(node.op)](_calculate(node.left), _calculate(node.right)))
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in _FUNCTIONS and len(node.args) == 1 and not node.keywords):
        return _FUNCTIONS[node.func.id](_calculate(node.args[0]))
    raise ValueError("Unknown expression")


class ExpressionLineEdit(FormattedLineEdit[float]):
    """Evaluate basic arithmetic, powers, sqrt and abs, rounded to decimals."""

    _placeholder = "12 * 5 or sqrt(144)"

    def __init__(self, text: str = "", parent: QtWidgets.QWidget | None = None, *, decimals: int = 3) -> None:
        if type(decimals) is not int or not 0 <= decimals <= 15:
            raise ValueError("decimals must be an integer from 0 to 15")
        self._decimals = decimals
        super().__init__(text, parent)

    def parseText(self, text: str) -> tuple[str, float]:
        if len(text) > 256 or not re.fullmatch(r"[a-zA-Z0-9.,+*/^%() \t-]+", text):
            raise ValueError("Expected a short arithmetic expression")
        expression = text.replace("^", "**").replace(",", ".")
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as exc:
            raise ValueError("Incomplete expression") from exc
        number = round(_calculate(tree.body), self._decimals)
        return _number_text(number), number


_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"

# Each group maps unit symbols to factors in a common reference unit.
_UNITS = (
    {"ns": "1e-9", "us": "1e-6", "ms": "1e-3", "s": "1", "min": "60", "h": "3600"},
    {"mHz": "1e-3", "Hz": "1", "kHz": "1e3", "MHz": "1e6", "GHz": "1e9"},
    {"nm": "1e-9", "um": "1e-6", "mm": "1e-3", "cm": "1e-2", "m": "1", "km": "1e3"},
    {"ug": "1e-6", "mg": "1e-3", "g": "1", "kg": "1e3"},
    {"uV": "1e-6", "mV": "1e-3", "V": "1", "kV": "1e3"},
    {"uA": "1e-6", "mA": "1e-3", "A": "1", "kA": "1e3"},
)


def _unit_info(symbol: str) -> tuple[int, Decimal]:
    if not isinstance(symbol, str):
        raise ValueError("Expected a unit symbol")
    symbol = symbol.replace("µ", "u").replace("μ", "u")
    for index, units in enumerate(_UNITS):
        if symbol in units:
            return index, Decimal(units[symbol])
    raise ValueError(f"Unknown unit {symbol!r}")


class QuantityLineEdit(FormattedLineEdit[float]):
    """Show a measurement in target_unit. Bare numbers use this unit."""

    def __init__(self, text: str = "", parent: QtWidgets.QWidget | None = None, *, target_unit: str = "ms") -> None:
        _unit_info(target_unit)
        self._target_unit = target_unit
        self._placeholder = target_unit
        super().__init__(text, parent)

    def targetUnit(self) -> str:
        return self._target_unit

    def setTargetUnit(self, unit: str) -> None:
        """Convert the current measurement or leave it unchanged on error."""
        if unit == self._target_unit:
            return
        _unit_info(unit)
        current = self.text().strip()
        if current:
            current, _ = self._convert(current, unit)
            if len(current) > self.maxLength():
                raise ValueError("Converted measurement exceeds the field length")
        if self.placeholderText() == self._target_unit:
            self.setPlaceholderText(unit)
        self._target_unit = unit
        self.setText(current)

    def parseText(self, text: str) -> tuple[str, float]:
        return self._convert(text, self._target_unit)

    def _convert(self, text: str, unit: str) -> tuple[str, float]:
        match = re.fullmatch(rf"({_NUMBER})\s*([a-zA-Zµμ]*)", text.replace(",", "."))
        if not match:
            raise ValueError("Expected a number with an optional unit")
        magnitude, symbol = match.groups()
        source, factor = _unit_info(symbol or self._target_unit)
        target, divisor = _unit_info(unit)
        if source != target:
            raise ValueError("Incompatible units")
        amount = Decimal(magnitude)
        number = _finite(float(amount * factor / divisor))
        if amount and not number:
            raise ValueError("Measurement is too small to represent")
        return f"{_number_text(number)} {unit}", number


def _unbracket(text: str) -> str:
    if (text[0], text[-1]) in (("(", ")"), ("[", "]")):
        return text[1:-1].strip()
    return text


def _integer_range(item: str) -> range:
    """Hyphen ranges include both ends. Slices use Python's exclusive stop."""
    integer = r"[+-]?\d{1,18}"
    if match := re.fullmatch(rf"({integer})\s*-\s*({integer})", item):
        start, stop = map(int, match.groups())
        step = 1 if start <= stop else -1
        return range(start, stop + step, step)
    if re.fullmatch(rf"{integer}(?:\s*:\s*{integer}){{1,2}}", item):
        return range(*map(int, item.split(":")))
    if re.fullmatch(integer, item):
        number = int(item)
        return range(number, number + 1)
    raise ValueError("Expected an integer or range")


class RangeListLineEdit(FormattedLineEdit[list[int]]):
    """Expand integer selections such as 1,3,7-9 or 0:10:2 in input order."""

    _placeholder = "1, 3, 7-9 or 0:10:2"

    def parseText(self, text: str) -> tuple[str, list[int]]:
        numbers = []
        for item in re.split("[,;]", _unbracket(text)):
            part = _integer_range(item.strip())
            if not part or len(part) > 10_000 - len(numbers):
                raise ValueError("Expected a nonempty selection of at most 10,000 integers")
            numbers.extend(part)
        # A long selection is easier to edit and copy in its original shorthand.
        return (str(numbers) if len(numbers) <= 64 else text), numbers


class VectorLineEdit(FormattedLineEdit[tuple[float, ...]]):
    """Parse coordinates with optional brackets and an optional fixed size."""

    _placeholder = "1, 2, 3"

    def __init__(self, text: str = "", parent: QtWidgets.QWidget | None = None, *, dimensions: int | None = None) -> None:
        if dimensions is not None and (type(dimensions) is not int or dimensions < 1):
            raise ValueError("dimensions must be a positive integer or None")
        self._dimensions = dimensions
        if dimensions is not None:
            self._placeholder = f"{dimensions} coordinates" if dimensions != 1 else "1 coordinate"
        super().__init__(text, parent)

    def parseText(self, text: str) -> tuple[str, tuple[float, ...]]:
        body = _unbracket(text)
        if ";" in body:
            body = body.replace(",", ".").replace(";", ",")
        parts = [part.strip() for part in body.split(",")] if "," in body else body.split()
        if not parts or (self._dimensions is not None and len(parts) != self._dimensions):
            raise ValueError("Unexpected number of coordinates")
        if not all(re.fullmatch(_NUMBER, part) for part in parts):
            raise ValueError("Expected numeric coordinates")
        values = tuple(_finite(float(part)) for part in parts)
        return "(" + ", ".join(map(_number_text, values)) + ")", values
