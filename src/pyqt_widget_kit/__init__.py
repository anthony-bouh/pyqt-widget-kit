"""Reusable PyQt6 widgets and graph helpers."""

from importlib import import_module
from typing import TYPE_CHECKING

from .button_groups import equalize_widths
from .buttons import (
    AddButton, BrowseButton, Button, ClearButton, ConfirmButton, DeleteButton, DuplicateButton,
    IconButton, IconMenuButton, OnOffButton, RemoveButton, RightLeftButton, UpDownButton,
)
from .combo_boxes import AutoWidthComboBox, HistoryComboBox, SearchableComboBox
from .file_inputs import DirectoryLineEdit, FileLineEdit
from .layouts import FormLayout, HBoxLayout, Label, VBoxLayout
from .line_edits import Condition, RegexLineEdit, StringFilterLineEdit
from .list_widgets import DynamicRowListWidget, EditableStringListWidget
from .multi_select import MultiSelectComboBox
from .pill_selector import FlowLayout, PillButton, PillSelector
from .rating import StarRatingWidget
from .resources import available_stylesheets, load_stylesheet, load_stylesheets, resource_path, stylesheet_path
from .sliders import FloatSlider, HorizontalSlider, RangeSlider
from .values import ValueAdapter, value_adapter
from .theme import DesignMetrics, apply_theme, design_metrics, restore_theme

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
    "AddButton",
    "AutoWidthComboBox",
    "BaseFigureWidget",
    "BrowseButton",
    "Button",
    "ClearButton",
    "Condition",
    "ConfirmButton",
    "DeleteButton",
    "DesignMetrics",
    "DirectoryLineEdit",
    "DuplicateButton",
    "DynamicRowListWidget",
    "EditableStringListWidget",
    "FigureSettings",
    "FigureSettingsPanel",
    "FileLineEdit",
    "FloatSlider",
    "FlowLayout",
    "FormLayout",
    "HBoxLayout",
    "HistoryComboBox",
    "HorizontalSlider",
    "IconButton",
    "IconMenuButton",
    "Label",
    "MultiSelectComboBox",
    "OnOffButton",
    "PillButton",
    "PillSelector",
    "RangeSlider",
    "RegexLineEdit",
    "RemoveButton",
    "RightLeftButton",
    "ScatterFigureWidget",
    "ScatterPointPayload",
    "SearchableComboBox",
    "StarRatingWidget",
    "StringFilterLineEdit",
    "UpDownButton",
    "VBoxLayout",
    "ValueAdapter",
    "apply_theme",
    "available_stylesheets",
    "design_metrics",
    "equalize_widths",
    "load_stylesheet",
    "load_stylesheets",
    "resource_path",
    "restore_theme",
    "stylesheet_path",
    "value_adapter",
]
