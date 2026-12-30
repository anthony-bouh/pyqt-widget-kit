"""Widgets assembled from controls, including optional graph components."""
from importlib import import_module
from typing import TYPE_CHECKING

from .file_inputs import DirectoryLineEdit, FileLineEdit
from .line_edits import Condition, RegexLineEdit, StringFilterLineEdit
from .regex_assistant import OpenAIRegexAssistant, RegexProvider, RegexRequest, RegexSuggestion
from .multi_select import MultiSelectComboBox
from .pill_selector import PillSelector
from .sliders import FloatSlider, RangeSlider
from .list_widgets import DynamicRowListWidget, EditableStringListWidget, LineEditListWidget

if TYPE_CHECKING:
    from .figure_controls import FigureSettingsPanel
    from .graph import BaseFigureWidget, FigureSettings
    from .scatter import ScatterFigureWidget, ScatterPointPayload


_PLOT_EXPORTS = {
    "BaseFigureWidget": ".graph",
    "FigureSettings": ".graph",
    "FigureSettingsPanel": ".figure_controls",
    "ScatterFigureWidget": ".scatter",
    "ScatterPointPayload": ".scatter",
}


def __getattr__(name: str):
    """Keep NumPy and pyqtgraph out of applications that only use form controls."""
    if name not in _PLOT_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(_PLOT_EXPORTS[name], __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_PLOT_EXPORTS))


__all__ = [
    "BaseFigureWidget", "Condition", "DirectoryLineEdit", "DynamicRowListWidget",
    "EditableStringListWidget", "FigureSettings", "FigureSettingsPanel", "FileLineEdit", "FloatSlider",
    "LineEditListWidget", "MultiSelectComboBox", "OpenAIRegexAssistant", "PillSelector", "RangeSlider",
    "RegexLineEdit", "RegexProvider", "RegexRequest", "RegexSuggestion",
    "ScatterFigureWidget", "ScatterPointPayload", "StringFilterLineEdit",
]
