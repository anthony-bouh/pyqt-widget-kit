"""Verify that live composites follow the same profiles as standalone controls."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtWidgets

import pyqt_widget_kit as kit


@pytest.fixture
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    kit.restore_theme(app)
    original = app.font()
    font = app.font()
    font.setPixelSize(11)
    app.setFont(font)
    try:
        yield app
    finally:
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        kit.restore_theme(app)
        app.setFont(original)


def settle(app):
    for _ in range(5):
        app.processEvents()


def test_composite_actions_and_editors_track_live_density(app):
    host = QtWidgets.QWidget()
    layout = kit.VBoxLayout(host)
    query = kit.RegexLineEdit()
    choices = kit.MultiSelectComboBox(items=["Red", "Blue"])
    slider = kit.RangeSlider()
    rows = kit.EditableStringListWidget()
    rows.addRow("Keep")
    row = rows.itemWidget(rows.item(0))
    for widget in (query, choices, slider, rows):
        layout.addWidget(widget)
    host.resize(640, 450)
    host.show()
    try:
        assert isinstance(query.lineEdit(), kit.LineEdit)
        assert isinstance(choices.button, kit.ComboBox)
        assert isinstance(choices.search, kit.LineEdit)
        assert isinstance(slider.lower_spin, kit.DoubleSpinBox)
        assert isinstance(row.editors[0], kit.LineEdit)
        for density in ("dense", "comfortable", "compact", "dense"):
            kit.apply_theme(app, theme="light", density=density)
            settle(app)
            metrics = kit.design_metrics()
            assert query.lineEdit().layout().contentsMargins().left() == metrics.inline_margin
            assert row.layout().spacing() == slider.layout().spacing() == metrics.inner_spacing
            assert choices.popup.layout().contentsMargins().left() == metrics.margin
            for control in (query, choices.button, slider.lower_spin, row.editors[0],
                            row.remove_button, row.duplicate_button):
                assert control.height() == metrics.height_for(control), type(control).__name__
            assert row.height() >= row.sizeHint().height()
            assert rows.minimumSizeHint().height() >= row.sizeHint().height() + 2 * rows.frameWidth()
            assert rows.to_list() == ["Keep"]
        choices.showPopup()
        for query_text in ("", "Blue", ""):
            choices.search.setText(query_text)
            settle(app)
            buttons = choices.popup.findChildren(QtWidgets.QPushButton)
            assert len(buttons) == 3
            assert len({(b.width(), b.height()) for b in buttons}) == 1
            assert all(b.width() >= b.sizeHint().width() for b in buttons)
    finally:
        choices.hidePopup()
        host.close()
        host.deleteLater()


def test_hover_toolbar_reflows_without_resizing_the_figure(app):
    chart = kit.BaseFigureWidget()
    panel = kit.FigureSettingsPanel(chart)
    chart.setFixedSize(390, 240)
    chart.show()
    panel.show()
    chart._show_hover_toolbar()
    try:
        assert isinstance(panel.mode_combo, kit.ComboBox)
        assert isinstance(panel.marker_size_spin, kit.SpinBox)
        for density in ("dense", "comfortable", "dense"):
            kit.apply_theme(app, theme="dark", density=density)
            settle(app)
            metrics = kit.design_metrics()
            toolbar = chart.hover_toolbar
            assert toolbar.layout().spacing() == panel.layout().spacing() == metrics.inner_spacing
            assert chart.rect().contains(toolbar.geometry())
            assert chart._overflow_button.isHidden() == (density == "dense")
            for button in (*chart.toolbar_buttons.values(), chart._overflow_button):
                assert button.width() == button.height() == metrics.height_for(button)
                if not button.isHidden():
                    assert toolbar.rect().contains(button.geometry())
    finally:
        panel.close()
        panel.deleteLater()
        chart.close()
        chart.deleteLater()
