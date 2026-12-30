"""PyQt Widget Kit public controls, design system, layouts and composite widgets."""
from typing import TYPE_CHECKING

from . import composite, icons
from .design import (
    ACCENTS, ButtonVariant, DEFAULT_ACCENT, DENSITIES, Density, DesignMetrics, Label, LabelVariant,
    THEMES, Theme, accent_color, design_metrics,
)
from .controls import (
    AddButton, AutoWidthComboBox, BrowseButton, Button, CheckBox, ClearButton, ComboBox, ConfirmButton,
    DateLineEdit, DeleteButton, DoubleSpinBox, DuplicateButton, DurationLineEdit, ExpressionLineEdit,
    FormattedLineEdit, HistoryComboBox, HorizontalSlider, IconButton, IconMenuButton, LineEdit, OnOffButton,
    PillButton, PlainTextEdit, QuantityLineEdit, RangeListLineEdit, RemoveButton, RightLeftButton,
    SearchableComboBox, SpinBox, StarRatingWidget, TextEdit, TimeLineEdit, UpDownButton, VectorLineEdit, set_invalid,
)
from .layouts import (
    FlowLayout, FormLayout, GridLayout, HBoxLayout, VBoxLayout, equalize_widths,
)
from .composite import (
    Condition, DirectoryLineEdit, DynamicRowListWidget, EditableStringListWidget, FileLineEdit,
    FloatSlider, LineEditListWidget, MultiSelectComboBox, OpenAIRegexAssistant, PillSelector, RangeSlider,
    RegexLineEdit, RegexProvider, RegexRequest, RegexSuggestion, StringFilterLineEdit,
)
from .resources import available_stylesheets, load_stylesheet, load_stylesheets, resource_path, stylesheet_path
from .theme import apply_theme, restore_theme
from .values import ValueAdapter, value_adapter

if TYPE_CHECKING:
    from .composite import BaseFigureWidget, FigureSettings, FigureSettingsPanel, ScatterFigureWidget, ScatterPointPayload


def __getattr__(name: str):
    """Load pyqtgraph only for applications which actually use plots."""
    if name not in composite._PLOT_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(composite, name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


__all__ = [
    "ACCENTS", "AddButton", "AutoWidthComboBox", "BaseFigureWidget", "BrowseButton", "Button",
    "ButtonVariant", "CheckBox", "ClearButton", "ComboBox", "Condition", "ConfirmButton",
    "DEFAULT_ACCENT", "DENSITIES", "DateLineEdit", "DeleteButton", "Density", "DesignMetrics", "DirectoryLineEdit",
    "DoubleSpinBox", "DuplicateButton", "DurationLineEdit", "DynamicRowListWidget", "EditableStringListWidget",
    "ExpressionLineEdit", "FigureSettings", "FigureSettingsPanel", "FileLineEdit", "FloatSlider", "FlowLayout",
    "FormLayout", "FormattedLineEdit",
    "GridLayout", "HBoxLayout", "HistoryComboBox", "HorizontalSlider", "IconButton", "IconMenuButton", "Label",
    "LabelVariant", "LineEdit", "LineEditListWidget", "MultiSelectComboBox", "OnOffButton", "OpenAIRegexAssistant",
    "PillButton", "PillSelector", "PlainTextEdit", "QuantityLineEdit", "RangeListLineEdit", "RangeSlider",
    "RegexLineEdit", "RegexProvider", "RegexRequest", "RegexSuggestion", "RemoveButton", "RightLeftButton",
    "ScatterFigureWidget", "ScatterPointPayload", "SearchableComboBox", "SpinBox", "StarRatingWidget",
    "StringFilterLineEdit", "THEMES", "TextEdit", "Theme", "TimeLineEdit", "UpDownButton", "VBoxLayout", "ValueAdapter",
    "VectorLineEdit",
    "accent_color", "apply_theme", "available_stylesheets", "design_metrics", "equalize_widths",
    "icons", "load_stylesheet", "load_stylesheets", "resource_path", "restore_theme", "set_invalid",
    "stylesheet_path", "value_adapter",
]
