"""Custom widgets share the same live colors and QSS values as kit controls."""

import os
from dataclasses import FrozenInstanceError
from unittest.mock import Mock, call

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets

import pyqt_widget_kit as kit


@pytest.fixture
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    kit.restore_theme(app)
    original = app.palette()
    try:
        yield app
    finally:
        kit.restore_theme(app)
        app.setPalette(original)


def test_tokens_follow_host_and_theme_without_mutating_previous_snapshots(app):
    sheet = app.styleSheet()
    palette = app.palette()
    palette.setColor(QtGui.QPalette.ColorRole.Highlight, QtGui.QColor("#314159"))
    palette.setColor(QtGui.QPalette.ColorRole.ButtonText, QtGui.QColor("#216487"))
    app.setPalette(palette)
    host = kit.theme_tokens()
    assert isinstance(host, kit.ThemeTokens)
    assert (host.accent, host.button_text) == ("#314159", "#216487")
    assert app.styleSheet() == sheet and app.palette() == palette
    with pytest.raises(FrozenInstanceError):
        host.text = "red"

    qss = ('QWidget[kitRole="badge"] { background: $base; color: $accent; '
           'border: $border solid $error; border-radius: $radius; padding: $pad; }')
    kit.apply_theme(app, theme="dark", density="dense", accent="blue", error="#fa3278", extra_qss=qss)
    dark = kit.theme_tokens()
    assert dark.accent == kit.accent_color("blue", "dark") == app.palette().highlight().color().name()
    assert dark.error == "#fa3278"
    assert dark.text == app.palette().text().color().name()
    assert dark.muted == app.palette().placeholderText().color().name()
    assert (dark.border, dark.radius, dark.pad) == ("1px", "4px", "5px")
    assert app.styleSheet().endswith(
        f'QWidget[kitRole="badge"] {{ background: {dark.base}; color: {dark.accent}; '
        f'border: {dark.border} solid {dark.error}; border-radius: {dark.radius}; padding: {dark.pad}; }}'
    )
    kit.apply_theme(app, theme="light", density="native", error=None)
    native = kit.theme_tokens()
    assert kit.design_metrics() is None
    assert native.border_color == app.palette().mid().color().name()
    assert native.accent == kit.accent_color("blue", "light") != dark.accent
    assert native.error != dark.error and native.pad != dark.pad
    kit.restore_theme(app)
    assert kit.theme_tokens() == host
    assert app.styleSheet() == sheet
    palette.setColor(QtGui.QPalette.ColorRole.Highlight, QtGui.QColor("#135791"))
    app.setPalette(palette)
    assert kit.theme_tokens().accent == "#135791"


def test_system_changes_refresh_tokens_and_qss(app, monkeypatch):
    class Hints(QtCore.QObject):
        colorSchemeChanged = QtCore.pyqtSignal(QtCore.Qt.ColorScheme)

        def colorScheme(self):
            return QtCore.Qt.ColorScheme.Light

    hints = Hints()
    monkeypatch.setattr(app, "styleHints", lambda: hints)
    kit.apply_theme(app, theme="system", accent="plum", extra_qss="/* $accent $text $error */")
    light = kit.theme_tokens()
    hints.colorSchemeChanged.emit(QtCore.Qt.ColorScheme.Dark)
    dark = kit.theme_tokens()
    assert light.accent != dark.accent == kit.accent_color("plum", "dark")
    assert app.styleSheet().endswith(f"/* {dark.accent} {dark.text} {dark.error} */")


def test_style_role_replaces_properties_and_repolishes_in_order(app, monkeypatch):
    widget = QtWidgets.QWidget()
    style = Mock()
    monkeypatch.setattr(widget, "style", lambda: style)
    kit.style_role(widget, "badge", variant="urgent", size="small")
    assert widget.property("kitRole") == "badge"
    assert widget.property("kitVariant") == "urgent"
    assert widget.property("kitSize") == "small"
    assert style.mock_calls == [call.unpolish(widget), call.polish(widget)]
    kit.style_role(widget, "status", variant=None)
    assert widget.property("kitRole") == "status"
    assert widget.property("kitVariant") is None
    assert widget.property("kitSize") is None
    monkeypatch.setattr(widget, "style", lambda: None)
    kit.style_role(widget, "custom")
    assert widget.property("kitRole") == "custom"


def test_style_role_refreshes_extra_qss_on_an_existing_widget(app):
    kit.apply_theme(app, extra_qss='QWidget[kitRole="badge"][kitVariant="warning"] { color: $error; }')
    widget = QtWidgets.QWidget()
    widget.ensurePolished()
    kit.style_role(widget, "badge", variant="warning")
    assert widget.palette().windowText().color().name() == kit.theme_tokens().error
    kit.style_role(widget, "badge")
    assert widget.palette().windowText().color().name() == kit.theme_tokens().window_text


def test_invalid_options_leave_active_theme_unchanged(app):
    kit.apply_theme(app, theme="dark", accent="plum")
    active = kit.theme_tokens()
    with pytest.raises(TypeError):
        kit.apply_theme(app, "light")
    with pytest.raises(TypeError):
        kit.design_metrics("compact")
    with pytest.raises(TypeError):
        kit.style_role(QtWidgets.QWidget(), "badge", "warning")
    with pytest.raises(TypeError):
        kit.apply_theme(app, extra_qss=42)
    with pytest.raises(ValueError):
        kit.apply_theme(app, accent="")
    with pytest.raises(ValueError):
        kit.apply_theme(app, error="unknown")
    assert kit.theme_tokens() == active
