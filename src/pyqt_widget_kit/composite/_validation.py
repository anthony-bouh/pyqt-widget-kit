"""Reusable file and filter checks, independent of Qt widgets."""

from __future__ import annotations

import operator
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

_REGEX_ERRORS = (re.error, OverflowError, RecursionError)


# Operators for string filter parsing/evaluation
_OPERATORS = {
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
    "==": operator.eq,
    "=": operator.eq,
    "!=": operator.ne,
    "<>": operator.ne,
}

_ORDER_OPS = {"<", ">", "<=", ">="}


@dataclass
class Condition:
    """One parsed key comparison returned by StringFilterLineEdit.conditions()."""

    key_pattern: re.Pattern
    op: str
    value: Any
    is_numeric: bool
    value_pattern: re.Pattern | None = field(default=None, kw_only=True)


def normalize_extensions(extensions: Sequence[str] | str) -> tuple[str, ...]:
    if isinstance(extensions, str):
        extensions = [extensions]
    names = [name.strip().lower().removeprefix("*").lstrip(".") for name in extensions]
    if any(not name or any(ch in name for ch in "*?;/\\() ") for name in names):
        raise ValueError("Expected file extensions such as 'csv' or '.h5'")
    return tuple(dict.fromkeys("." + name for name in names))


def file_error(text: str, mode: Literal["open", "save"], extensions: tuple[str, ...]) -> str:
    if not text:
        return ""
    path = Path(text)
    if extensions and not path.name.lower().endswith(extensions):
        return "Expected " + " or ".join(extensions)
    if mode == "open" and not path.is_file():
        return "Choose an existing file."
    if mode == "save" and (not path.parent.is_dir() or path.is_dir() or not path.name):
        return "Choose a filename in an existing folder."
    return ""


def compile_pattern(text: str, *, regex_enabled: bool, multiple: bool, case_sensitive: bool) -> re.Pattern | None:
    raw = text.strip()
    if not raw:
        return None
    parts = [part.strip() for part in raw.split(";") if part.strip()] if multiple else [raw]
    if not parts:
        return None
    if not regex_enabled:
        parts = [re.escape(part) for part in parts]
    pattern = parts[0] if len(parts) == 1 else "|".join(f"(?:{part})" for part in parts)
    return re.compile(pattern, 0 if case_sensitive else re.IGNORECASE)


def build_condition(key: str, op: str, value: str, *, regex_enabled: bool) -> Condition:
    if op not in _OPERATORS:
        raise ValueError(f"Unsupported operator '{op}'")

    try:
        numeric_value = float(value)
        is_numeric = True
        final_value: Any = numeric_value
        value_pattern = None
    except ValueError:
        is_numeric = False
        final_value = value
        try:
            value_pattern = re.compile(value) if regex_enabled else None
        except _REGEX_ERRORS as exc:
            raise ValueError(f"Invalid value regex: {exc}") from exc

    try:
        key_pattern = re.compile(key) if regex_enabled else re.compile(re.escape(key))
    except _REGEX_ERRORS as exc:
        raise ValueError(f"Invalid key regex: {exc}") from exc
    return Condition(key_pattern=key_pattern, op=op, value=final_value, is_numeric=is_numeric, value_pattern=value_pattern)


def parse_conditions(text: str, build: Callable[[str, str, str], Condition]) -> list[Condition]:
    """Parse semicolon-separated comparisons using the supplied condition builder."""
    conditions: list[Condition] = []
    parts = [p.strip() for p in text.split(';') if p.strip()]
    if not parts:
        return conditions

    pattern = re.compile(r"(.+?)(<=|>=|==|!=|<>|<|>|=)(.*)")
    for raw in parts:
        match = pattern.fullmatch(raw)
        if not match:
            raise ValueError(f"Cannot parse '{raw}'")
        key, op, value = (s.strip() for s in match.groups())
        if not key or not value:
            raise ValueError(f"Missing key/value in '{raw}'")
        condition = build(key, op, value)
        conditions.append(condition)

    return conditions


def matches_conditions(conditions: Sequence[Condition], values: dict[str, Any]) -> bool:
    for cond in conditions:
        compare = _OPERATORS[cond.op]
        for key, raw in values.items():
            if not cond.key_pattern.search(str(key)):
                continue
            try:
                if cond.is_numeric:
                    matched = compare(float(raw), cond.value)
                elif cond.value_pattern and cond.op not in _ORDER_OPS:
                    found = cond.value_pattern.search(str(raw)) is not None
                    matched = compare(found, True)
                else:
                    matched = compare(str(raw), cond.value)
            except (TypeError, ValueError, OverflowError):
                continue
            if matched:
                break
        else:
            return False
    return True
