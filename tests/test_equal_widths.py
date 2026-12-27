"""Responsive width groups containing ordinary Qt and kit actions."""

import gc
import os
import weakref

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtWidgets

from pyqt_widget_kit import AddButton, ConfirmButton, apply_theme, restore_theme
from pyqt_widget_kit.button_groups import equalize_widths
from pyqt_widget_kit.theme import design_metrics


@pytest.fixture
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    restore_theme(app)
    yield app
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    restore_theme(app)


def _settle(app):
    for _ in range(4):
        app.processEvents()


def test_equalize_live_kit_and_qt_actions(app):
    host = QtWidgets.QWidget()
    row = QtWidgets.QHBoxLayout(host)
    create = AddButton("New")
    cancel = QtWidgets.QPushButton("Cancel")
    icon = AddButton()
    for button in (create, cancel, icon):
        row.addWidget(button)
    equalize_widths(create, cancel, icon)

    def check():
        _settle(app)
        profile = design_metrics()
        floor = profile.button_min_width if profile else 0
        assert create.width() == cancel.width() == max(floor, create.sizeHint().width(), cancel.sizeHint().width())
        assert icon.width() == icon.height()

    try:
        host.show()
        check()
        for density in ("dense", "comfortable", "compact", "native"):
            apply_theme(app, "light", density=density)
            check()
        # Even with both dimensions fixed, changing text or icons should resize the group.
        cancel.setFixedHeight(cancel.height())
        cancel.setText("Discard all pending document changes")
        check()
        widest = cancel.width()
        cancel.setText("No")
        check()
        assert cancel.width() < widest
        cancel.setIcon(create.icon())
        cancel.setIconSize(QtCore.QSize(100, 16))
        check()
        create.setText("")
        _settle(app)
        assert create.width() == create.height()
        create.setText("Recreate")
        font = create.font()
        font.setPixelSize(28)
        create.setFont(font)
        check()
    finally:
        host.close()
        host.deleteLater()


def test_groups_can_change_and_survive_deletion_of_first_button(app):
    first = ConfirmButton("Save all changes in this folder")
    second = QtWidgets.QPushButton("No")
    third = AddButton("New")
    separate = QtWidgets.QPushButton("Other")
    old_width = first.sizeHint().width()
    equalize_widths(first, second, third, separate, minimum_width=123)
    assert old_width == second.width() == third.width() == separate.width()
    equalize_widths(separate, minimum_width=200)
    first.deleteLater()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    _settle(app)
    assert second.width() == third.width() == max(123, second.sizeHint().width(), third.sizeHint().width())
    assert separate.width() == max(200, separate.sizeHint().width())
    second_ref = weakref.ref(second)
    del second
    gc.collect()
    assert second_ref() is None


def test_minimum_width_override_and_validation(app):
    apply_theme(app, "dark", density="dense")
    button = QtWidgets.QPushButton("OK")
    equalize_widths(button, button, minimum_width=0)
    assert button.width() == button.sizeHint().width()
    with pytest.raises(ValueError, match="non-negative"):
        equalize_widths(button, minimum_width=-1)
    with pytest.raises(TypeError, match="buttons"):
        equalize_widths(button, QtWidgets.QLabel())
