from __future__ import annotations

import re
from collections.abc import Iterable
from itertools import islice
from typing import TYPE_CHECKING, Any, List

from PyQt6 import QtWidgets
from PyQt6.QtCore import QEvent, QSignalBlocker, Qt, pyqtSignal, pyqtSlot

from . import _validation
from ._input_frame import InputFrame
from ._validation import Condition, _REGEX_ERRORS
from .regex_assistant import RegexProvider
from ..controls.buttons import ClearButton, IconButton

if TYPE_CHECKING:
    from ._regex_popup import RegexAssistantPopup


class RegexLineEdit(InputFrame):
    """
    Composite line edit with regex-aware validation, toggles, and signals.

    Features:
    - Regex toggle button to switch between regex mode and plain text (auto-escapes when off).
    - Case-sensitivity toggle button (`Aa`) that drives the compiled pattern flags.
    - Multi-regex toggle to allow `;`-separated patterns.
    - Live validation with border feedback and `validityChanged` signal.
    - Optional inline Clear action. It moves to More options in narrow fields.
    - Optional beta assistant for editing a draft with live sample matches.
    - Connect filterChanged() to refresh results once after each validated edit.
    - Helper APIs: `setTextWithoutValidation`, `setExample`, `compiledRegex`, `isValid`.

    Example of use:

    >>> regex_line_edit = RegexLineEdit()
    >>> regex_line_edit.setPlaceholderText("Enter regex...")
    >>> regex_line_edit.validityChanged.connect(lambda is_valid: print("Valid" if is_valid else "Invalid"))
    >>> regex_line_edit.textChanged.connect(lambda text: print(f"Text changed: {text}"))
    >>> regex_line_edit.caseSensitivityChanged.connect(lambda cs: print("Case Sensitive" if cs else "Case Insensitive"))

    """

    filterChanged = pyqtSignal()
    validityChanged = pyqtSignal(bool)
    textChanged = pyqtSignal(str)
    regexEnabledChanged = pyqtSignal(bool)
    caseSensitivityChanged = pyqtSignal(bool)
    multiRegexEnabledChanged = pyqtSignal(bool)
    suggestionApplied = pyqtSignal(str)
    assistanceFailed = pyqtSignal(str)

    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        multi_regex_enabled: bool = False,
        *,
        clear_button: bool = False,
        assistant: RegexProvider | None = None,
    ) -> None:

        super().__init__(parent)

        self._current_valid = True
        self._regex_enabled = True
        self._case_sensitive = True
        self._multi_regex_enabled = multi_regex_enabled
        self._example = ''
        self._forced_error = ""
        self._line_edit.textChanged.connect(self._handle_text_change)

        self._button_case = IconButton("svg/letter-case.svg", "Match case enabled.")
        self._button_case.setCheckable(True)
        self._button_case.setChecked(True)
        self._button_case.toggled.connect(self._toggle_case_mode)
        self._add_action(self._button_case)

        self._button_multi_regex = IconButton("svg/multiple-alt.svg", self._multi_tooltip())
        self._button_multi_regex.setCheckable(True)
        self._button_multi_regex.setChecked(multi_regex_enabled)
        self._button_multi_regex.toggled.connect(self._toggle_multi_regex_mode)
        self._add_action(self._button_multi_regex)

        self._button_regex = IconButton("svg/regex.svg", "Regex search enabled.")
        self._button_regex.setCheckable(True)
        self._button_regex.setChecked(True)
        self._button_regex.toggled.connect(self._toggle_regex_mode)
        self._add_action(self._button_regex)
        self._clear_button: ClearButton | None = None
        self._assistant: RegexProvider | None = None
        self._assistant_button: IconButton | None = None
        self._assistant_popup: RegexAssistantPopup | None = None
        self._samples: tuple[str, ...] = ()
        self._configure_actions(multi_regex_enabled)
        self.setClearButtonEnabled(clear_button)
        self.setAssistant(assistant)

        self._update_status('Enter a Python regular expression (optional).', True)

    def _handle_text_change(self, text: str) -> None:
        self._sync_clear_button()
        self._validate_regex(text)
        self.textChanged.emit(text)
        self.filterChanged.emit()

    def _compile(self, text: str) -> re.Pattern | None:
        return _validation.compile_pattern(
            text, regex_enabled=self._regex_enabled, multiple=self._multi_regex_enabled,
            case_sensitive=self._case_sensitive,
        )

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
        if self._assistant_button:
            self._assistant_button.setEnabled(enabled)
        if enabled:
            self._button_regex.setToolTip('Regex search enabled.')
            self._validate_regex(self.text())
        else:
            self._button_regex.setToolTip('Regex search disabled.')
            self._update_status('Regex disabled; using plain text search.', True)
        self.regexEnabledChanged.emit(enabled)
        self.textChanged.emit(self.text())
        self.filterChanged.emit()

    def _toggle_case_mode(self, enabled: bool) -> None:
        self._case_sensitive = enabled
        self._button_case.setToolTip('Match case enabled.' if enabled else 'Match case disabled.')
        self._validate_regex(self.text())
        self.caseSensitivityChanged.emit(enabled)
        self.filterChanged.emit()

    def _multi_tooltip(self) -> str:
        return 'Multiple regex enabled (use ";" to separate).' if self._multi_regex_enabled else 'Multiple regex disabled.'

    def _toggle_multi_regex_mode(self, enabled: bool) -> None:
        self._multi_regex_enabled = enabled
        self._button_multi_regex.setToolTip(self._multi_tooltip())
        self._validate_regex(self.text())
        self.multiRegexEnabledChanged.emit(enabled)
        self.filterChanged.emit()

    def eventFilter(self, obj, event) -> bool:
        if obj is self._line_edit and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                if self._assistant_popup and self._assistant_popup.isVisible():
                    self._assistant_popup.hide()
                else:
                    self._line_edit.clear()
                return True
            if (event.key() == Qt.Key.Key_Space and event.modifiers() == Qt.KeyboardModifier.ControlModifier
                    and self._assistant_button and self._assistant_button.isEnabled()):
                self.showAssistant()
                return True
        return super().eventFilter(obj, event)

    def setPlaceholderText(self, text: str) -> None:
        self._line_edit.setPlaceholderText(text)

    def setText(self, text: str) -> None:
        self._line_edit.setText(text)

    def setTextWithoutValidation(self, text: str) -> None:
        """Set text without emitting validation or change signals."""
        if self._assistant_popup:
            self._assistant_popup.hide()
        with QSignalBlocker(self), QSignalBlocker(self._line_edit):
            self._line_edit.setText(text)
            self._sync_clear_button()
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

    def clearButton(self) -> ClearButton | None:
        """Return the optional action, which is hidden when empty or in overflow."""
        return self._clear_button

    def isClearButtonEnabled(self) -> bool:
        return self._clear_button is not None

    def setClearButtonEnabled(self, enabled: bool) -> None:
        if enabled == self.isClearButtonEnabled():
            return
        if enabled:
            self._clear_button = ClearButton(tooltip="Clear search (Esc)")
            self._clear_button.hide()
            self._clear_button.clicked.connect(self._clear_search)
            self._add_action(self._clear_button)
        else:
            self._clear_button.deleteLater()
            self._clear_button = None
        self._configure_actions(self._button_multi_regex in self._secondary)

    def _clear_search(self) -> None:
        self._line_edit.setFocus()
        self._line_edit.clear()

    def _sync_clear_button(self) -> None:
        if self._clear_button and (self._clear_button in self._secondary) != bool(self.text()):
            self._configure_actions(self._button_multi_regex in self._secondary)

    def _configure_actions(self, multiple: bool) -> None:
        actions = {self._button_case: "Match case"}
        if multiple:
            actions[self._button_multi_regex] = "Multiple patterns"
        else:
            self._button_multi_regex.hide()
        if self._clear_button and self.text():
            actions[self._clear_button] = "Clear search"
        if self._assistant_button:
            actions[self._assistant_button] = "Regex assistant"
        self._set_secondary_actions(actions)

    def setAssistant(self, assistant: RegexProvider | None) -> None:
        """Enable the beta assistant, replace its provider or remove it with None."""
        if assistant is not None and not callable(assistant):
            raise TypeError("assistant must be callable or None")
        if assistant is self._assistant:
            return
        if self._assistant_popup:
            self._assistant_popup.hide()
            self._assistant_popup.deleteLater()
            self._assistant_popup = None
        self._assistant = assistant
        if assistant is None:
            self._assistant_button.deleteLater()
            self._assistant_button = None
        elif self._assistant_button is None:
            self._assistant_button = IconButton("svg/lightbulb-on.svg", "Regex assistant (Ctrl+Space)")
            self._assistant_button.setEnabled(self._regex_enabled)
            self._assistant_button.clicked.connect(self.showAssistant)
            self._add_action(self._assistant_button)
        self._configure_actions(self._button_multi_regex in self._secondary)

    def assistantButton(self) -> IconButton | None:
        """Return the optional assistant action, also available in More options."""
        return self._assistant_button

    def setSamples(self, samples: Iterable[str]) -> None:
        """Preview against the first 100 local examples without sending them to the provider."""
        if isinstance(samples, str):
            raise TypeError("Pass an iterable of sample strings")
        values = tuple(islice(samples, 100))
        if not all(isinstance(s, str) for s in values):
            raise TypeError("Each sample must be a string")
        if self._assistant_popup:
            self._assistant_popup.hide()
        self._samples = values

    @pyqtSlot()
    def showAssistant(self, instruction: str = "") -> None:
        """Edit a draft in regex mode. Only an explicit AI request contacts the provider."""
        if self._assistant is None or not self._regex_enabled or not self.isEnabled():
            return
        if self._assistant_popup is None:
            from ._regex_popup import RegexAssistantPopup

            self._assistant_popup = RegexAssistantPopup(self, self._assistant)
            self.filterChanged.connect(self._assistant_popup.hide)
        self._assistant_popup.openPanel(instruction, self._samples)

    def setMultiRegexEnabled(self, enabled: bool) -> None:
        self._configure_actions(enabled)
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
        before = self._current_valid
        self._forced_error = (reason or "Invalid input.") if invalid else ""
        self._validate_regex(self.text())
        if before != self._current_valid:
            self.filterChanged.emit()

    def compiledRegex(self) -> re.Pattern | None:
        """Return the same combined pattern used by live validation."""
        if not self._current_valid:
            return None
        try:
            return self._compile(self.text())
        except _REGEX_ERRORS:
            # setTextWithoutValidation() explicitly bypasses live validation.
            return None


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

        self._line_edit.setPlaceholderText("key==value; other>=10")
        self._line_edit.textChanged.connect(self._handle_text_change)

        self._button_regex = IconButton("svg/regex.svg", "Regex comparison enabled for keys/values.")
        self._button_regex.setCheckable(True)
        self._button_regex.setChecked(True)
        self._button_regex.toggled.connect(self._toggle_regex_mode)
        self._add_action(self._button_regex)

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
        return _validation.build_condition(key, op, value, regex_enabled=self._regex_enabled)

    def parse_conditions(self, text: str) -> List[Condition]:
        return _validation.parse_conditions(text, self.build_condition)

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
        return self._current_valid and _validation.matches_conditions(self._cached_conditions, values)
