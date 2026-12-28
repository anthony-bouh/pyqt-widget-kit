"""Public editor contracts for mixed Qt and kit forms."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
from PyQt6.QtCore import Qt

import pyqt_widget_kit as kit
from pyqt_widget_kit import controls


@pytest.fixture
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    kit.restore_theme(app)
    original = app.style().name()
    app.setStyle("Fusion")
    try:
        yield app
    finally:
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        kit.restore_theme(app)
        app.setStyle(original)


def test_standard_fields_keep_qt_geometry_as_density_changes(app):
    names = ("LineEdit", "ComboBox", "SpinBox", "DoubleSpinBox", "TextEdit", "PlainTextEdit", "CheckBox")
    host = QtWidgets.QWidget()
    form = kit.FormLayout(host)
    rows = []
    for name in names:
        field_type, qt_type = getattr(kit, name), getattr(QtWidgets, "Q" + name)
        field, reference = field_type(), qt_type()
        assert isinstance(field, qt_type)
        assert getattr(controls, name) is field_type
        form.addRow(field, reference)
        rows.append((field, reference))
    host.show()
    try:
        for density in ("dense", "comfortable", "compact", "native"):
            kit.apply_theme(app, "light", density=density)
            app.processEvents()
            for field, reference in rows:
                assert field.sizeHint().height() == reference.sizeHint().height(), type(field)
    finally:
        host.close()
        host.deleteLater()


def test_invalid_state_repaints_without_mutating_the_form(app):
    color = QtGui.QColor("#db295c")
    kit.apply_theme(app, "light", density="dense", error=color.name())
    field = kit.LineEdit("draft")
    field.show()
    try:
        app.processEvents()
        field.selectAll()
        changes = QtTest.QSignalSpy(field.textChanged)
        original_size = field.sizeHint()
        field.setInvalid(True)
        assert field.isInvalid()
        assert field.selectedText() == "draft"
        assert field.sizeHint() == original_size
        image = field.grab().toImage()
        assert image.pixelColor(image.width() // 2, 0) == color
        kit.set_invalid(field, False)
        assert not field.isInvalid()
        assert field.text() == "draft"
        assert not changes
        raw = QtWidgets.QLineEdit()
        kit.set_invalid(raw, True)
        assert raw.property("invalid") is True
    finally:
        field.close()
        field.deleteLater()


def wheel_up(widget):
    event = QtGui.QWheelEvent(
        QtCore.QPointF(), QtCore.QPointF(), QtCore.QPoint(), QtCore.QPoint(0, 120),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.ScrollUpdate, False,
    )
    QtWidgets.QApplication.sendEvent(widget, event)
    return event.isAccepted()


@pytest.mark.parametrize("kind", [kit.SpinBox, kit.DoubleSpinBox, kit.ComboBox, kit.AutoWidthComboBox])
def test_form_wheel_policy_keeps_keyboard_and_restores_native_behavior(app, kind):
    field = kind()
    if isinstance(field, QtWidgets.QComboBox):
        field.addItems(["A", "B", "C", "D"])
        field.setCurrentIndex(2)
        current = field.currentIndex
    else:
        field.setValue(2)
        current = field.value
    field.show()
    try:
        field.setFocus()
        app.processEvents()
        policy = field.focusPolicy()
        field.setWheelEnabled(False)
        assert not field.isWheelEnabled()
        assert not wheel_up(field)
        assert current() == 2
        QtTest.QTest.keyClick(field, Qt.Key.Key_Up)
        after_key = current()
        assert after_key != 2
        field.setWheelEnabled(True)
        assert field.focusPolicy() == policy
        assert wheel_up(field)
        assert current() != after_key
    finally:
        field.close()
        field.deleteLater()


def test_shared_variant_names_are_validated(app):
    with pytest.raises(ValueError, match="label variant"):
        kit.Label("Test", variant="invalid")
    with pytest.raises(ValueError, match="button variant"):
        kit.IconButton("svg/check.svg", variant="invalid")


def test_searchable_combo_tracks_density_until_given_an_explicit_icon_size(app):
    combo = kit.SearchableComboBox()
    custom = kit.SearchableComboBox()
    custom.setIconSize(QtCore.QSize(12, 12))
    for mode in ("dense", "comfortable", "compact"):
        kit.apply_theme(app, density=mode)
        edge = kit.design_metrics().small_icon_size
        assert combo.iconSize() == QtCore.QSize(edge, edge)
        assert custom.iconSize() == QtCore.QSize(12, 12)


def test_full_size_switch_follows_controls_and_can_return_to_density_default(app):
    switch = kit.OnOffButton(button_size="control")
    default = kit.OnOffButton()
    button = kit.Button("Apply")
    for mode in ("native", "dense", "compact", "comfortable", "dense"):
        kit.apply_theme(app, density=mode)
        for field in (switch, default, button):
            field.ensurePolished()
        assert switch.sizeHint().height() == button.sizeHint().height()
        switch.setSwitchHeight(25)
        assert switch.sizeHint().height() == 25
        switch.setSwitchHeight(None)
        assert switch.sizeHint() == default.sizeHint()
        if mode in ("native", "dense"):
            assert switch.sizeHint().height() == 16
        switch.setSwitchHeight("control")
    with pytest.raises(ValueError):
        switch.setSwitchHeight("unknown")
