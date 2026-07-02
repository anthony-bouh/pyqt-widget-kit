from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtGui, QtWidgets

from pyqt_widget_kit.file_inputs import DirectoryLineEdit


@pytest.fixture(scope="module")
def qapp() -> QtWidgets.QApplication:
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    return app


def test_directory_line_edit_tracks_line_edit_focus(
    qapp: QtWidgets.QApplication,
) -> None:
    widget = DirectoryLineEdit()

    assert widget.property("focused") is False

    qapp.sendEvent(widget._line_edit, QtGui.QFocusEvent(QtGui.QFocusEvent.Type.FocusIn))
    assert widget.property("focused") is True

    qapp.sendEvent(widget._line_edit, QtGui.QFocusEvent(QtGui.QFocusEvent.Type.FocusOut))
    assert widget.property("focused") is False

    widget.close()
    widget.deleteLater()
