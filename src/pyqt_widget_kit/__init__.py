"""PyQt Widget Kit public controls, design system, layouts and composite widgets."""
from typing import TYPE_CHECKING

from . import composite
from .design import (
    ACCENTS, ButtonVariant, DEFAULT_ACCENT, DENSITIES, Density, DesignMetrics, Label, LabelVariant,
    THEMES, Theme, accent_color, design_metrics,
)
from .controls import (
    AddButton, AutoWidthComboBox, BrowseButton, Button, CheckBox, ClearButton, ComboBox, ConfirmButton,
    DateLineEdit, DeleteButton, DoubleSpinBox, DuplicateButton, HistoryComboBox, IconButton, IconMenuButton, LineEdit,
    HorizontalSlider, OnOffButton, PillButton, PlainTextEdit, RemoveButton, RightLeftButton, SearchableComboBox, SpinBox,
    StarRatingWidget, TextEdit, UpDownButton, set_invalid,
)
from .layouts import (
    FlowLayout, FormLayout, GridLayout, HBoxLayout, VBoxLayout, equalize_widths,
)
from .composite import (
    Condition, DirectoryLineEdit, DynamicRowListWidget, EditableStringListWidget, FileLineEdit,
    FloatSlider, LineEditListWidget, MultiSelectComboBox, PillSelector, RangeSlider,
    RegexLineEdit, StringFilterLineEdit,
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
    "DoubleSpinBox", "DuplicateButton", "DynamicRowListWidget", "EditableStringListWidget",
    "FigureSettings", "FigureSettingsPanel", "FileLineEdit", "FloatSlider", "FlowLayout", "FormLayout",
    "GridLayout", "HBoxLayout", "HistoryComboBox", "HorizontalSlider", "IconButton", "IconMenuButton", "Label",
    "LabelVariant", "LineEdit", "LineEditListWidget", "MultiSelectComboBox", "OnOffButton", "PillButton", "PillSelector",
    "PlainTextEdit", "RangeSlider", "RegexLineEdit", "RemoveButton", "RightLeftButton",
    "ScatterFigureWidget", "ScatterPointPayload", "SearchableComboBox", "SpinBox", "StarRatingWidget",
    "StringFilterLineEdit", "THEMES", "TextEdit", "Theme", "UpDownButton", "VBoxLayout", "ValueAdapter",
    "accent_color", "apply_theme", "available_stylesheets", "design_metrics", "equalize_widths",
    "load_stylesheet", "load_stylesheets", "resource_path", "restore_theme", "set_invalid",
    "stylesheet_path", "value_adapter",
]
