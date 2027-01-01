"""The root namespace is the contract for downstream code."""

import inspect
import subprocess
import sys
from pathlib import Path
from typing import get_args, is_typeddict

import pytest
from PyQt6 import QtWidgets

import pyqt_widget_kit as kit


def test_api_groups_describe_exactly_the_public_api():
    assert set(kit.API_GROUPS) == {
        "controls", "composite", "layouts", "theme", "design", "values", "icons", "extension_points",
    }
    names = []
    for group in kit.API_GROUPS.values():
        assert group
        for name, notes in group.items():
            names.append(name)
            assert set(notes) == {"purpose", "when_to_use"}
            assert all(value.strip() and len(value.splitlines()) == 1 for value in notes.values())
            assert getattr(kit, name) is not None
    assert kit.__all__ == sorted(names) == sorted(set(names))
    assert [name for name in dir(kit) if not name.startswith("_")] == kit.__all__
    assert get_args(kit.Accent) == kit.ACCENTS
    for kind in (kit.FormattedLineEdit, *kit.FormattedLineEdit.__subclasses__()):
        if kind.__module__.startswith("pyqt_widget_kit."):
            assert kind.__name__ in kit.API_GROUPS["controls"]


def test_only_the_root_reexports_public_symbols():
    for package in (kit.controls, kit.design, kit.composite, kit.layouts, kit.styles):
        assert not set(vars(package)).intersection(kit.__all__)
    for name in ("resource_path", "load_stylesheet", "load_stylesheets", "available_stylesheets", "stylesheet_path"):
        assert not hasattr(kit, name)
    assert kit.CheckBox is not QtWidgets.QCheckBox
    assert issubclass(kit.CheckBox, QtWidgets.QCheckBox)
    for button in (kit.UpDownButton, kit.RightLeftButton, kit.OnOffButton):
        assert not hasattr(button, "switch")


def test_no_implicit_theme_or_plot_import():
    code = """
import sys
from PyQt6.QtWidgets import QApplication
app = QApplication([])
app.setStyleSheet("QWidget { color: red; }")
before = app.palette(), app.styleSheet()
import pyqt_widget_kit as kit
assert (app.palette(), app.styleSheet()) == before
controls = [kit.Button("Save"), kit.LineEdit(), kit.RegexLineEdit(), kit.Label("Details")]
assert kit.design_metrics() is None
assert (app.palette(), app.styleSheet()) == before
assert "pyqtgraph" not in sys.modules and "numpy" not in sys.modules
assert "BaseFigureWidget" in dir(kit)
assert kit.BaseFigureWidget.__name__ == "BaseFigureWidget"
"""
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).resolve().parents[1] / "src")


def test_public_options_are_explicit_and_keyword_only():
    for name in kit.__all__:
        obj = getattr(kit, name)
        if is_typeddict(obj) or not (inspect.isclass(obj) or inspect.isfunction(obj)):
            continue
        for param in inspect.signature(obj).parameters.values():
            assert param.kind != param.VAR_KEYWORD, name
            if param.kind == param.VAR_POSITIONAL:
                assert obj is kit.equalize_widths and param.name == "buttons"
            if param.default is not param.empty and param.name not in {"text", "parent"}:
                assert param.kind == param.KEYWORD_ONLY, (name, param.name)
    for cls in (kit.IconButton, kit.FileLineEdit, kit.DirectoryLineEdit):
        assert inspect.signature(cls).parameters["text"].kind == inspect.Parameter.KEYWORD_ONLY


def test_invalid_options_are_rejected():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    host = QtWidgets.QWidget()
    with pytest.raises(TypeError):
        kit.IconButton(kit.icons.play(), "tooltip")
    with pytest.raises(TypeError):
        kit.Label(host)
    with pytest.raises(TypeError):
        kit.Button(kit.icons.play(), "Go")
    with pytest.raises(TypeError):
        kit.SearchableComboBox(selection_only="false")
    with pytest.raises(TypeError):
        kit.VBoxLayout(sections="false")
    with pytest.raises(TypeError):
        kit.IconButton(kit.icons.play(), symbolic="false")
    with pytest.raises(TypeError):
        kit.LineEditListWidget(read_only="false")
    with pytest.raises(TypeError):
        kit.icons.play(color=1)
    with pytest.raises(ValueError):
        kit.DirectoryLineEdit(max_history=-1)
    with pytest.raises(ValueError):
        kit.FloatSlider(decimals=True)
    with pytest.raises(TypeError):
        kit.DynamicRowListWidget("factory")
    with pytest.raises(TypeError):
        kit.RegexLineEdit(host, True)
    with pytest.raises(TypeError):
        kit.SearchableComboBox(host, 15)
    with pytest.raises(TypeError):
        kit.FlowLayout(host, 2, 4)
    for size in (0, -1, True, "unknown"):
        with pytest.raises(ValueError):
            kit.IconButton(kit.icons.play(), button_size=size)
        with pytest.raises(ValueError):
            kit.OnOffButton(button_size=size)
        with pytest.raises(ValueError):
            kit.AddButton(icon_size=size)
    assert app.instance() is app


def test_packaged_assets_and_templates():
    from pyqt_widget_kit._resources import _render_stylesheet, _resource_path
    from pyqt_widget_kit.theme import _APPLICATION_SHEETS, _style_values, _widget_stylesheet

    for path in ("svg/folder.svg", "svg/dummy.svg", "svg/file-icons/color/file-pdf.svg"):
        icon_path = Path(_resource_path(path))
        assert icon_path.name == Path(path).name
        assert icon_path.is_file()

    stylesheet = _widget_stylesheet()
    assert 'InputFrame[invalid="true"]' in stylesheet
    assert "PillButton:checked" in stylesheet
    assert 'pyqtWidgetKitRole="base-figure-plot"' in stylesheet
    assert "BaseFigureWidgetHoverToolbar" in stylesheet
    assert "QScrollBar" not in stylesheet
    values = _style_values()
    for name in _APPLICATION_SHEETS:
        assert "$" not in _render_stylesheet(name, values)
