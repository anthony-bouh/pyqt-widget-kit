from __future__ import annotations

import operator
import re
from dataclasses import dataclass
from typing import Any, List, Optional, Pattern

from PyQt6 import QtWidgets
from PyQt6.QtCore import QEvent, QSignalBlocker, Qt, pyqtSignal

from ._input_frame import InputFrame
from .buttons import IconButton

_REGEX_ERRORS = (re.error, OverflowError, RecursionError)


# Operators for string filter parsing/evaluation
NUMERIC_OPS = {
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
    "==": operator.eq,
    "=": operator.eq,
    "!=": operator.ne,
    "<>": operator.ne,
}

STRING_ORDER_OPS = {
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
}


@dataclass
class Condition:
    key_pattern: Pattern
    op: str
    value: Any
    is_numeric: bool
    value_pattern: Optional[Pattern] = None


class RegexLineEdit(InputFrame):
    """
    Composite line edit with regex-aware validation, toggles, and signals.
    
    Features:
    - Regex toggle button to switch between regex mode and plain text (auto-escapes when off).
    - Case-sensitivity toggle button (`Aa`) that drives the compiled pattern flags.
    - Multi-regex toggle to allow `;`-separated patterns.
    - Live validation with border feedback and `validityChanged` signal.
    - Helper APIs: `setTextWithoutValidation`, `setExample`, `compiledRegex`, `isValid`.
    
    Example of use:
    
    >>> regex_line_edit = RegexLineEdit()
    >>> regex_line_edit.setPlaceholderText("Enter regex...")
    >>> regex_line_edit.validityChanged.connect(lambda is_valid: print("Valid" if is_valid else "Invalid"))
    >>> regex_line_edit.textChanged.connect(lambda text: print(f"Text changed: {text}"))
    >>> regex_line_edit.caseSensitivityChanged.connect(lambda cs: print("Case Sensitive" if cs else "Case Insensitive"))
        
    """

    validityChanged = pyqtSignal(bool)
    textChanged = pyqtSignal(str)
    regexEnabledChanged = pyqtSignal(bool)
    caseSensitivityChanged = pyqtSignal(bool)
    multiRegexEnabledChanged = pyqtSignal(bool)

    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        multi_regex_enabled: bool = False,
    ) -> None:
        
        super().__init__(parent)
        
        self._current_valid = True
        self._regex_enabled = True
        self._case_sensitive = True
        self._multi_regex_enabled = multi_regex_enabled
        self._example = ''
        self._forced_error = ""
        layout = self.layout()
        self._line_edit.textChanged.connect(self._handle_text_change)

        self._button_case = IconButton("svg/letter-case.svg", "Match case enabled.")
        self._button_case.setCheckable(True)
        self._button_case.setChecked(True)
        self._button_case.toggled.connect(self._toggle_case_mode)
        layout.addWidget(self._button_case)

        self._button_multi_regex = IconButton("svg/multiple-alt.svg", self._multi_tooltip())
        self._button_multi_regex.setCheckable(True)
        self._button_multi_regex.setChecked(multi_regex_enabled)
        self._button_multi_regex.setVisible(multi_regex_enabled)
        self._button_multi_regex.toggled.connect(self._toggle_multi_regex_mode)
        layout.addWidget(self._button_multi_regex)
        
        self._button_regex = IconButton("svg/regex.svg", "Regex search enabled.")
        self._button_regex.setCheckable(True)
        self._button_regex.setChecked(True)
        self._button_regex.toggled.connect(self._toggle_regex_mode)
        layout.addWidget(self._button_regex)
        
        self._update_status('Enter a Python regular expression (optional).', True)

    def _handle_text_change(self, text: str) -> None:
        self._validate_regex(text)
        self.textChanged.emit(text)

    def _compile(self, text: str) -> re.Pattern | None:
        raw = text.strip()
        if not raw:
            return None
        parts = self._split_patterns(raw)
        if not parts:
            return None
        if not self._regex_enabled:
            parts = [re.escape(part) for part in parts]
        flags = 0 if self._case_sensitive else re.IGNORECASE
        return re.compile(self._join_patterns(parts), flags)

    def _validate_regex(self, text: str) -> None:
        if not self._regex_enabled:
            self._update_status("Regex disabled. Using plain text search.", True)
            return
        try:
            pattern = self._compile(text)
        except _REGEX_ERRORS as exc:
            self._update_status(f"Invalid regex: {exc}", False)
        else:
            self._update_status("Regex is valid." if pattern else self._example or "Regex not set.", True)

    def _update_status(self, tooltip: str, is_valid: bool) -> None:
        effective_valid = is_valid and not self._forced_error
        self._show_status(self._forced_error or tooltip, effective_valid)
        if self._current_valid != effective_valid:
            self._current_valid = effective_valid
            self.validityChanged.emit(effective_valid)

    def _toggle_regex_mode(self, enabled: bool) -> None:
        self._regex_enabled = enabled
        if enabled:
            self._button_regex.setToolTip('Regex search enabled.')
            self._validate_regex(self.text())
        else:
            self._button_regex.setToolTip('Regex search disabled.')
            self._update_status('Regex disabled; using plain text search.', True)
        self.regexEnabledChanged.emit(enabled)
        self.textChanged.emit(self.text())

    def _toggle_case_mode(self, enabled: bool) -> None:
        self._case_sensitive = enabled
        self._button_case.setToolTip('Match case enabled.' if enabled else 'Match case disabled.')
        self._validate_regex(self.text())
        self.caseSensitivityChanged.emit(enabled)

    def _multi_tooltip(self) -> str:
        return 'Multiple regex enabled (use ";" to separate).' if self._multi_regex_enabled else 'Multiple regex disabled.'

    def _toggle_multi_regex_mode(self, enabled: bool) -> None:
        self._multi_regex_enabled = enabled
        self._button_multi_regex.setToolTip(self._multi_tooltip())
        self._validate_regex(self.text())
        self.multiRegexEnabledChanged.emit(enabled)

    def eventFilter(self, obj, event) -> bool:
        if obj is self._line_edit and event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
            self._line_edit.clear()
            return True
        return super().eventFilter(obj, event)

    def setPlaceholderText(self, text: str) -> None:
        self._line_edit.setPlaceholderText(text)

    def setText(self, text: str) -> None:
        self._line_edit.setText(text)
    
    def setTextWithoutValidation(self, text: str) -> None:
        """Set text without emitting validation or change signals."""
        with QSignalBlocker(self), QSignalBlocker(self._line_edit):
            self._line_edit.setText(text)
            self._update_status(self._example if not text.strip() else "", True)

    def text(self) -> str:
        return self._line_edit.text()

    def setRegexEnabled(self, enabled: bool) -> None:
        self._button_regex.setChecked(enabled)

    def isRegexEnabled(self) -> bool:
        return self._regex_enabled

    def setCaseSensitivity(self, enabled: bool) -> None:
        self._button_case.setChecked(enabled)

    def isCaseSensitive(self) -> bool:
        return self._case_sensitive

    def setMultiRegexEnabled(self, enabled: bool) -> None:
        self._button_multi_regex.setVisible(enabled)
        self._button_multi_regex.setChecked(enabled)

    def isMultiRegexEnabled(self) -> bool:
        return self._multi_regex_enabled

    def setExample(self, example: str) -> None:
        """Set an example placeholder and tooltip when empty."""
        self._example = example or ''
        if not self._line_edit.text():
            self._line_edit.setPlaceholderText(self._example)
            self._line_edit.setToolTip(self._example)

    def lineEdit(self) -> QtWidgets.QLineEdit:
        """Expose the underlying line edit."""
        return self._line_edit

    def isValid(self) -> bool:
        """Return whether the current regex is valid."""
        return self._current_valid
    
    def isInvalid(self) -> bool:
        """Return whether the current regex is invalid."""
        return not self._current_valid

    def setForcedInvalid(self, invalid: bool = True, reason: str | None = None) -> None:
        """
        Force an invalid state regardless of regex correctness, useful for external checks.
        Clearing it re-evaluates the current text to restore regular validation.
        """
        self._forced_error = (reason or "Invalid input.") if invalid else ""
        self._validate_regex(self.text())

    def compiledRegex(self) -> re.Pattern | None:
        """Return the same combined pattern used by live validation."""
        if not self._current_valid:
            return None
        try:
            return self._compile(self.text())
        except _REGEX_ERRORS:
            # setTextWithoutValidation() explicitly bypasses live validation.
            return None

    def _split_patterns(self, text: str) -> list[str]:
        if not self._multi_regex_enabled:
            return [text]
        return [part.strip() for part in text.split(';') if part.strip()]

    def _join_patterns(self, parts: list[str]) -> str:
        if len(parts) == 1:
            return parts[0]
        return '|'.join(f'(?:{part})' for part in parts)


class StringFilterLineEdit(InputFrame):
    """
    Line edit with quick parsing/validation of string/numeric filter expressions.

    Examples of accepted filters (separated by ';'):
        sensor/temperature >= 30
        status == ok; cycle < 10
        name == foo.*bar              # when regex mode enabled (value uses regex)

    Example of use:
        >>> f = StringFilterLineEdit()
        >>> f.setText("sensor/temperature>=30;status==ok")
        >>> f.isValid()
        True
        >>> f.conditions()
        [Condition(...), ...]
        >>> f.matches({"sensor/temperature": 32, "status": "ok"})
        True
    """

    validityChanged = pyqtSignal(bool)
    textChanged = pyqtSignal(str)
    regexEnabledChanged = pyqtSignal(bool)
    enabledChanged = pyqtSignal(bool)
    conditionsChanged = pyqtSignal(list)

    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._current_valid = True
        self._regex_enabled = True
        self._enabled = True
        self._cached_conditions: list[Condition] = []

        layout = self.layout()
        self._line_edit.setPlaceholderText("key==value; other>=10")
        self._line_edit.textChanged.connect(self._handle_text_change)

        self._button_regex = IconButton("svg/regex.svg", "Regex comparison enabled for keys/values.")
        self._button_regex.setCheckable(True)
        self._button_regex.setChecked(True)
        self._button_regex.toggled.connect(self._toggle_regex_mode)
        layout.addWidget(self._button_regex)

        self._update_status('Enter filters like key==value; key2>=5', True)

    def _toggle_regex_mode(self, enabled: bool) -> None:
        self._regex_enabled = enabled
        self._button_regex.setToolTip('Regex comparison enabled for keys/values.' if enabled else 'Regex disabled; using plain text.')
        self._handle_text_change(self.text())
        self.regexEnabledChanged.emit(enabled)

    def _handle_text_change(self, text: str) -> None:
        conditions = []
        valid = True
        if not self._enabled:
            message = "Filter disabled."
        elif not text.strip():
            message = "No filter set."
        else:
            try:
                conditions = self.parse_conditions(text.strip())
                message = "Filters are valid."
            except ValueError as exc:
                message = f"Invalid filter: {exc}"
                valid = False
        self._cached_conditions = conditions
        self._update_status(message, valid)
        self.conditionsChanged.emit(self.conditions())
        self.textChanged.emit(text)

    def _update_status(self, tooltip: str, is_valid: bool) -> None:
        self._show_status(tooltip, is_valid)
        if self._current_valid != is_valid:
            self._current_valid = is_valid
            self.validityChanged.emit(is_valid)

    def build_condition(self, key: str, op: str, value: str) -> Condition:
        if op not in NUMERIC_OPS and op not in STRING_ORDER_OPS and op not in ('==', '=', '!=', '<>'):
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
                value_pattern = re.compile(value) if self._regex_enabled else None
            except _REGEX_ERRORS as exc:
                raise ValueError(f"Invalid value regex: {exc}") from exc

        try:
            key_pattern = re.compile(key) if self._regex_enabled else re.compile(re.escape(key))
        except _REGEX_ERRORS as exc:
            raise ValueError(f"Invalid key regex: {exc}") from exc
        return Condition(key_pattern=key_pattern, op=op, value=final_value, is_numeric=is_numeric, value_pattern=value_pattern)

    def parse_conditions(self, text: str) -> List[Condition]:
        """
        Parse a filter string into Condition objects.

        Format: `<key> <op> <value>` separated by ';'.
        """
        conditions: List[Condition] = []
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
            condition = self.build_condition(key, op, value)
            conditions.append(condition)

        return conditions

    def conditions(self) -> List[Condition]:
        """Return last parsed conditions (empty if invalid/disabled)."""
        return list(self._cached_conditions)

    def isValid(self) -> bool:
        return self._current_valid
    
    def isInvalid(self) -> bool:
        return not self._current_valid

    def isEnabledFilter(self) -> bool:
        return self._enabled

    def setText(self, text: str) -> None:
        self._line_edit.setText(text)

    def text(self) -> str:
        return self._line_edit.text()

    def setPlaceholderText(self, text: str) -> None:
        self._line_edit.setPlaceholderText(text)

    def setRegexEnabled(self, enabled: bool) -> None:
        self._button_regex.setChecked(enabled)

    def isRegexEnabled(self) -> bool:
        return self._regex_enabled

    def setFilterEnabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self._handle_text_change(self.text())
        self.enabledChanged.emit(enabled)

    def regexButton(self) -> QtWidgets.QPushButton:
        return self._button_regex

    def matches(self, values: dict[str, Any]) -> bool:
        """
        Evaluate the current conditions against a mapping of values.

        A condition matches if any key in the mapping satisfies the key pattern
        and the corresponding value passes the comparison.
        """
        # An incomplete expression must never silently widen a search.
        if not self._current_valid:
            return False
        conditions = self.conditions()
        if not conditions:
            return True

        for cond in conditions:
            condition_matched = False
            op_func = NUMERIC_OPS.get(cond.op) or STRING_ORDER_OPS.get(cond.op) or NUMERIC_OPS.get(cond.op)

            for key, raw_val in values.items():
                if not cond.key_pattern.search(str(key)):
                    continue

                try:
                    if cond.is_numeric:
                        val = float(raw_val)
                        condition_matched = bool(op_func(val, cond.value))
                    else:
                        sval = str(raw_val)
                        if cond.value_pattern:
                            if cond.op in ('==', '='):
                                condition_matched = bool(cond.value_pattern.search(sval))
                            elif cond.op in ('!=', '<>'):
                                condition_matched = not bool(cond.value_pattern.search(sval))
                            elif cond.op in STRING_ORDER_OPS:
                                condition_matched = bool(op_func(sval, str(cond.value)))
                        else:
                            if cond.op in ('==', '='):
                                condition_matched = (sval == str(cond.value))
                            elif cond.op in ('!=', '<>'):
                                condition_matched = (sval != str(cond.value))
                            elif cond.op in STRING_ORDER_OPS and op_func:
                                condition_matched = bool(op_func(sval, str(cond.value)))
                    if condition_matched:
                        break
                except Exception:
                    # Ignore values that cannot be coerced and continue searching
                    continue

            if not condition_matched:
                return False

        return True
