"""Keyboard and string API checks for DateLineEdit."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtWidgets
from PyQt6.QtCore import QDate, Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import DateLineEdit, value_adapter


@pytest.fixture(scope="module", autouse=True)
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def field(app):
    form = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(form)
    date = DateLineEdit()
    layout.addWidget(date)
    layout.addWidget(QtWidgets.QLineEdit())
    form.show()
    date.setFocus()
    app.processEvents()
    yield date
    form.close()
    form.deleteLater()


@pytest.mark.parametrize("entry", ["2/6", "6-2", "02.06", "0206"])
def test_missing_year_on_tab(field, entry):
    finished = QSignalSpy(field.editingFinished)
    QTest.keyClicks(field, entry)
    assert field.text() == entry and field.isValid()
    QTest.keyClick(field, Qt.Key.Key_Tab)
    assert not field.hasFocus()
    assert field.text() == f"02/06/{QDate.currentDate().year()}"
    assert len(finished) == 1 and field.hasAcceptableInput()


def test_enter_expands_before_notifying_listeners(field):
    events = []
    field.returnPressed.connect(lambda: events.append(("return", field.text())))
    field.editingFinished.connect(lambda: events.append(("finished", field.text())))
    QTest.keyClicks(field, "2/6/26")
    assert field.text() == "2/6/26" and not field.isInvalid()
    changes = QSignalSpy(field.textChanged)
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert list(changes) == [["02/06/2026"]]
    assert events == [("return", "02/06/2026"), ("finished", "02/06/2026")]


@pytest.mark.parametrize(("entry", "expected"), [
    ("26-6-2", "02/06/2026"),
    ("2026-06-02", "02/06/2026"),
    ("2026-12-31", "31/12/2026"),
    (" 2 / 6 / 26 ", "02/06/2026"),
    ("29.2.00", "29/02/2000"),
    ("1/1/99", "01/01/2099"),
    ("020626", "02/06/2026"),
    ("02061985", "02/06/1985"),
    (" ", ""),
])
def test_string_input(entry, expected):
    field = DateLineEdit(entry)
    assert isinstance(field, QtWidgets.QLineEdit)
    assert field.text() == expected
    assert field.isValid() and not field.isInvalid()


@pytest.mark.parametrize("key", [Qt.Key.Key_Tab, Qt.Key.Key_Return])
def test_invalid_date_waits_for_commit_and_can_be_corrected(field, key):
    finished = QSignalSpy(field.editingFinished)
    pressed = QSignalSpy(field.returnPressed)
    QTest.keyClicks(field, "31/4")
    assert not field.isInvalid() and not field.isValid()
    QTest.keyClick(field, key)
    assert field.text() == "31/4" and field.isInvalid()
    assert not finished and not pressed
    field.setFocus()
    field.selectAll()
    field.insert("2024-2-29")
    assert field.isValid() and not field.isInvalid()
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert field.text() == "29/02/2024"
    assert len(finished) == len(pressed) == 1


@pytest.mark.parametrize("entry", ["29/2/1900", "29/2/26", "13-2", "6/13", "0/2", "2/6-26", "2/", "bad"])
def test_invalid_programmatic_input_survives_until_cleared(entry):
    field = DateLineEdit()
    field.setText(entry)
    assert field.text() == entry and not field.isValid() and field.isInvalid()
    field.clear()
    assert field.text() == "" and field.isValid() and not field.isInvalid()


def test_value_adapter_uses_formatted_strings():
    field = DateLineEdit()
    adapter = value_adapter(field)
    changes = QSignalSpy(adapter.changed)
    adapter.write("2/6/26")
    adapter.write("2026-12-31", notify=False)
    assert list(changes) == [["02/06/2026"]]
    assert adapter.read() == "31/12/2026"
