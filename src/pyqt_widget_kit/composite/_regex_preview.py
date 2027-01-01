"""Run assistant requests away from the editor and bound local sample searches."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

from PyQt6 import QtCore

from ._validation import _REGEX_ERRORS, compile_pattern
from .regex_assistant import RegexProvider, RegexRequest, RegexSuggestion


# Python's re engine can hold the GIL throughout a search. Use a short-lived
# interpreter with a deadline for both typed and suggested patterns, passing data
# through stdin. Neither samples nor patterns become command-line arguments.
_SEARCH = """
import json, re, sys
pattern, flags, samples = json.load(sys.stdin)
search = re.compile(pattern, flags).search
print(json.dumps([bool(search(text)) for text in samples]))
"""


def _match_samples(pattern: re.Pattern, samples: tuple[str, ...]) -> list[bool]:
    if not samples:
        return []
    if getattr(sys, "frozen", False) or not sys.executable:
        raise ValueError("Sample previews need a Python interpreter. Clear the samples to continue.")
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-c", _SEARCH],
            input=json.dumps([pattern.pattern, pattern.flags, samples]).encode("ascii"),
            env={k: v for k, v in os.environ.items() if k != "OPENAI_API_KEY"},
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=2,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Sample matching timed out. Try a simpler pattern.") from exc
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError("Could not run the local sample preview.") from exc
    return json.loads(result.stdout)


class PreviewJob(QtCore.QObject):
    """A pool task with no reference to the widget, even after it is closed."""

    finished = QtCore.pyqtSignal(object)

    def __init__(self, provider: RegexProvider | None, request: RegexRequest, samples: tuple[str, ...]) -> None:
        super().__init__()
        self.provider = provider
        self.request = request
        self.samples = samples
        self.suggestion: RegexSuggestion | None = None
        self.matches: list[bool] = []
        self.error = ""

    def _suggestion(self) -> RegexSuggestion:
        if self.provider is None:
            return RegexSuggestion(self.request.pattern)
        suggestion = self.provider(self.request)
        if isinstance(suggestion, str):
            suggestion = RegexSuggestion(suggestion)
        if not isinstance(suggestion, RegexSuggestion) or not isinstance(suggestion.explanation, str):
            raise ValueError("The provider returned an invalid suggestion.")
        if self.request.action == "Explain":
            if not suggestion.explanation.strip():
                raise ValueError("The provider did not return an explanation.")
            suggestion = RegexSuggestion(self.request.pattern, explanation=suggestion.explanation)
        text = suggestion.pattern
        if not isinstance(text, str) or not text.isprintable() or len(text) > 2048:
            raise ValueError("Expected one line of regex with at most 2,048 characters.")
        return suggestion

    def run(self) -> None:
        try:
            suggestion = self._suggestion()
            pattern = compile_pattern(
                suggestion.pattern, regex_enabled=True, multiple=self.request.multiple,
                case_sensitive=self.request.case_sensitive,
            )
            if pattern is None:
                if self.provider is not None:
                    raise ValueError("The provider returned an empty pattern.")
                # Clearing a RegexLineEdit removes the filter.
                self.matches = [True] * len(self.samples)
            else:
                self.matches = _match_samples(pattern, self.samples)
            self.suggestion = suggestion
        except _REGEX_ERRORS as exc:
            label = "Invalid pattern" if self.provider is None else "Invalid suggested pattern"
            self.error = f"{label} — {exc}"
        except Exception as exc:
            # A failing application-supplied provider must not escape a Qt callback.
            self.error = str(exc) or "The assistant could not produce a suggestion."
        self.finished.emit(self)
