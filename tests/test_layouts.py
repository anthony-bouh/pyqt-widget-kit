"""Density changes, host overrides, and label typography in ordinary Qt forms."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtWidgets

from pyqt_widget_kit import apply_theme, design_metrics, restore_theme
from pyqt_widget_kit.design import Label
from pyqt_widget_kit.layouts import FlowLayout, FormLayout, GridLayout, HBoxLayout, VBoxLayout


@pytest.fixture
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    restore_theme(app)
    yield app
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    restore_theme(app)


@pytest.mark.parametrize("layout_type", [VBoxLayout, HBoxLayout, FormLayout, GridLayout])
def test_existing_layouts_follow_density_and_revert_to_host(app, layout_type):
    host = QtWidgets.QWidget()
    outer = layout_type(host)
    original = outer.contentsMargins(), outer.spacing()
    for density in ("dense", "compact", "comfortable", "native", "dense"):
        apply_theme(app, density=density)
        metrics = design_metrics()
        if metrics is None:
            assert (outer.contentsMargins(), outer.spacing()) == original
        else:
            assert outer.contentsMargins() == QtCore.QMargins(*([metrics.margin] * 4))
            assert outer.spacing() == metrics.spacing
    restore_theme(app)
    assert (outer.contentsMargins(), outer.spacing()) == original
    host.deleteLater()


def test_flow_spacing_follows_profile_unless_overridden(app):
    host = QtWidgets.QWidget()
    flow = FlowLayout(host)
    for density in ("dense", "comfortable", "compact"):
        apply_theme(app, density=density)
        assert flow.spacing() == design_metrics().inner_spacing
    flow.setSpacing(0)
    apply_theme(app, density="comfortable")
    assert flow.spacing() == 0
    host.deleteLater()


def test_nested_layouts_and_custom_settings(app):
    apply_theme(app, density="dense")
    host = QtWidgets.QWidget()
    outer = VBoxLayout(sections=True)
    host.setLayout(outer)
    form = FormLayout()
    buttons = HBoxLayout()
    outer.addLayout(form)
    outer.addLayout(buttons)
    metrics = design_metrics()
    assert outer.contentsMargins().left() == metrics.margin
    assert outer.spacing() == metrics.section_spacing
    assert form.contentsMargins().isNull() and buttons.contentsMargins().isNull()
    assert form.horizontalSpacing() == form.verticalSpacing() == buttons.spacing() == metrics.spacing

    outer.setContentsMargins(2, 4, 6, 8)
    form.setHorizontalSpacing(23)
    buttons.setSpacing(0)
    buttons.setContentsMargins(QtCore.QMargins(0, 0, 1, 0))
    apply_theme(app, density="comfortable")
    assert outer.contentsMargins() == QtCore.QMargins(2, 4, 6, 8)
    assert outer.spacing() == design_metrics().section_spacing
    assert form.horizontalSpacing() == 23 and form.verticalSpacing() == design_metrics().spacing
    assert buttons.spacing() == 0 and buttons.contentsMargins().right() == 1
    outer.unsetContentsMargins()
    assert outer.contentsMargins().top() == design_metrics().margin
    host.deleteLater()


def test_label_roles_follow_palette_and_parent_font(app):
    host = QtWidgets.QWidget()
    layout = VBoxLayout(host)
    title = Label("Settings", variant="title")
    section = Label("Appearance", host, variant="section")
    caption = Label("Choose a theme", variant="caption")
    error = Label("Invalid value", variant="error")
    plain = Label("Normal")
    for label in (title, section, caption, error, plain):
        layout.addWidget(label)
    host.show()
    try:
        for mode, points in (("dark", 16), ("light", 12)):
            apply_theme(app, mode, density="dense", error="#ce3344")
            font = host.font()
            font.setPointSize(points)
            host.setFont(font)
            app.processEvents()
            assert title.font().bold() and title.font().pointSizeF() > points
            assert section.font().bold() and section.font().pointSizeF() == points
            assert caption.palette().windowText() == app.palette().placeholderText()
            assert error.palette().windowText().color().name() == "#ce3344"
            assert plain.palette().windowText() == app.palette().windowText()
        font.setPixelSize(23)
        host.setFont(font)
        assert title.font().pixelSize() > section.font().pixelSize() == 23
        with pytest.raises(ValueError, match="variant"):
            Label(variant="unknown")
    finally:
        host.close()
        host.deleteLater()
