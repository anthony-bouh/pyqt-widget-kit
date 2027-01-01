"""Public API of PyQt Widget Kit. Styling is opt-in via apply_theme()."""
from importlib import import_module as _import_module
from importlib.resources import files as _files
from pathlib import Path as _Path
from typing import TYPE_CHECKING as _TYPE_CHECKING

from . import icons
from ._api import API_GROUPS
from .composite._validation import Condition
from .composite.file_inputs import DirectoryLineEdit, FileLineEdit
from .composite.line_edits import RegexLineEdit, StringFilterLineEdit
from .composite.list_widgets import DynamicRowListWidget, EditableStringListWidget, LineEditListWidget, RowAction
from .composite.multi_select import MultiSelectComboBox
from .composite.pill_selector import PillSelector
from .composite.regex_assistant import OpenAIRegexAssistant, RegexProvider, RegexRequest, RegexSuggestion
from .composite.sliders import FloatSlider, RangeSlider
from .controls.buttons import (
    AddButton, BrowseButton, Button, ButtonSize, ClearButton, ConfirmButton, DeleteButton, DuplicateButton,
    IconButton, IconMenuButton, OnOffButton, RemoveButton, RightLeftButton, SwitchSize, UpDownButton,
)
from .controls.combo_boxes import AutoWidthComboBox, ComboBox, HistoryComboBox, SearchableComboBox
from .controls.date_line_edit import DateLineEdit, DurationLineEdit, TimeLineEdit
from .controls.formatted_line_edit import FormattedLineEdit
from .controls.inputs import CheckBox, DoubleSpinBox, LineEdit, PlainTextEdit, SpinBox, TextEdit, set_invalid
from .controls.numeric_line_edits import ExpressionLineEdit, QuantityLineEdit, RangeListLineEdit, VectorLineEdit
from .controls.pills import PillButton
from .controls.rating import StarRatingWidget
from .controls.sliders import HorizontalSlider
from .design._tokens import ThemeTokens
from .design.colors import ACCENTS, DEFAULT_ACCENT, THEMES, Accent, Theme, accent_color
from .design.density import DENSITIES, Density, design_metrics
from .design.metrics import DesignMetrics
from .design.typography import Label
from .design.variants import ButtonVariant, LabelVariant
from .layouts.boxes import FormLayout, GridLayout, HBoxLayout, VBoxLayout
from .layouts.button_groups import equalize_widths
from .layouts.flow import FlowLayout
from .styles._roles import style_role
from .theme import apply_theme, restore_theme, theme_tokens
from .values import ValueAdapter, ValueRole, value_adapter

if _TYPE_CHECKING:
    from .composite.figure_controls import FigureSettingsPanel
    from .composite.graph import BaseFigureWidget, FigureSettings
    from .composite.scatter import ScatterFigureWidget, ScatterPointPayload


_PLOT_EXPORTS = {
    "BaseFigureWidget": ".composite.graph",
    "FigureSettings": ".composite.graph",
    "FigureSettingsPanel": ".composite.figure_controls",
    "ScatterFigureWidget": ".composite.scatter",
    "ScatterPointPayload": ".composite.scatter",
}


def __getattr__(name: str):
    """Load pyqtgraph only for applications which actually use plots."""
    if name not in _PLOT_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(_import_module(_PLOT_EXPORTS[name], __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted([name for name in globals() if name.startswith("_")] + __all__)


def agent_guide_path() -> _Path:
    """Locate AGENT_RULES.md beside the installed catalog.json."""
    return _Path(str(_files("pyqt_widget_kit").joinpath("agent", "AGENT_RULES.md")))


__all__ = [
    "ACCENTS", "API_GROUPS", "Accent", "AddButton", "AutoWidthComboBox", "BaseFigureWidget", "BrowseButton",
    "Button", "ButtonSize", "ButtonVariant", "CheckBox", "ClearButton", "ComboBox", "Condition", "ConfirmButton",
    "DEFAULT_ACCENT", "DENSITIES", "DateLineEdit", "DeleteButton", "Density", "DesignMetrics",
    "DirectoryLineEdit", "DoubleSpinBox", "DuplicateButton", "DurationLineEdit", "DynamicRowListWidget",
    "EditableStringListWidget", "ExpressionLineEdit", "FigureSettings", "FigureSettingsPanel", "FileLineEdit",
    "FloatSlider", "FlowLayout", "FormLayout", "FormattedLineEdit", "GridLayout", "HBoxLayout",
    "HistoryComboBox", "HorizontalSlider", "IconButton", "IconMenuButton", "Label", "LabelVariant",
    "LineEdit", "LineEditListWidget", "MultiSelectComboBox", "OnOffButton", "OpenAIRegexAssistant",
    "PillButton", "PillSelector", "PlainTextEdit", "QuantityLineEdit", "RangeListLineEdit", "RangeSlider",
    "RegexLineEdit", "RegexProvider", "RegexRequest", "RegexSuggestion", "RemoveButton", "RightLeftButton", "RowAction",
    "ScatterFigureWidget", "ScatterPointPayload", "SearchableComboBox", "SpinBox", "StarRatingWidget",
    "StringFilterLineEdit", "SwitchSize", "THEMES", "TextEdit", "Theme", "ThemeTokens", "TimeLineEdit", "UpDownButton",
    "VBoxLayout", "ValueAdapter", "ValueRole", "VectorLineEdit", "accent_color", "agent_guide_path", "apply_theme",
    "design_metrics", "equalize_widths", "icons", "restore_theme", "set_invalid", "style_role",
    "theme_tokens", "value_adapter",
]
