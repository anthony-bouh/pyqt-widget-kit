"""Keyboard behavior and value conversions for formatted string fields."""

import os
from datetime import date, time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest

import pyqt_widget_kit as kit


@pytest.fixture(scope="module", autouse=True)
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.mark.parametrize(("create", "entry", "display", "expected"), [
    (kit.DateLineEdit, "26-6-2", "02/06/2026", date(2026, 6, 2)),
    (kit.TimeLineEdit, "9", "09:00:00", time(9)),
    (kit.TimeLineEdit, "930", "09:30:00", time(9, 30)),
    (kit.TimeLineEdit, "9:5", "09:05:00", time(9, 5)),
    (kit.TimeLineEdit, "143025", "14:30:25", time(14, 30, 25)),
    (kit.TimeLineEdit, "0000", "00:00:00", time(0)),
    (kit.DurationLineEdit, "90s", "00:01:30", 90.0),
    (kit.DurationLineEdit, "1h30", "01:30:00", 5400.0),
    (kit.DurationLineEdit, "1.5h", "01:30:00", 5400.0),
    (kit.DurationLineEdit, "2h15m30s", "02:15:30", 8130.0),
    (kit.DurationLineEdit, "25:05", "25:05:00", 90300.0),
    (kit.DurationLineEdit, "1 min 2s 50ms", "00:01:02.050", 62.05),
    (kit.DurationLineEdit, "2,5", "00:00:02.500", 2.5),
    (kit.ExpressionLineEdit, "12*5", "60", 60.0),
    (kit.ExpressionLineEdit, "100/3", "33.333", 33.333),
    (kit.ExpressionLineEdit, "2^10", "1024", 1024.0),
    (kit.ExpressionLineEdit, "2,5", "2.5", 2.5),
    (kit.ExpressionLineEdit, "sqrt(144)", "12", 12.0),
    (kit.ExpressionLineEdit, "-2^2 + 3*(1+1)", "2", 2.0),
    (kit.ExpressionLineEdit, "abs(-5) % 2", "1", 1.0),
    (kit.ExpressionLineEdit, "1e-1 + 0.2", "0.3", 0.3),
    (kit.QuantityLineEdit, "1.5s", "1500 ms", 1500.0),
    (kit.QuantityLineEdit, "250 µs", "0.25 ms", 0.25),
    (kit.QuantityLineEdit, "-2,5", "-2.5 ms", -2.5),
    (kit.RangeListLineEdit, "1-5", "[1, 2, 3, 4, 5]", [1, 2, 3, 4, 5]),
    (kit.RangeListLineEdit, "1,3,7-9", "[1, 3, 7, 8, 9]", [1, 3, 7, 8, 9]),
    (kit.RangeListLineEdit, "0:10:2", "[0, 2, 4, 6, 8]", [0, 2, 4, 6, 8]),
    (kit.RangeListLineEdit, "3-1; 0; -3--2", "[3, 2, 1, 0, -3, -2]", [3, 2, 1, 0, -3, -2]),
    (kit.RangeListLineEdit, "6:0:-2,2", "[6, 4, 2, 2]", [6, 4, 2, 2]),
    (kit.VectorLineEdit, "1, 2, 3", "(1, 2, 3)", (1.0, 2.0, 3.0)),
    (kit.VectorLineEdit, "(1;2;3)", "(1, 2, 3)", (1.0, 2.0, 3.0)),
    (kit.VectorLineEdit, "[1,25; -2,5]", "(1.25, -2.5)", (1.25, -2.5)),
    (kit.VectorLineEdit, "1e-2 0 -3", "(0.01, 0, -3)", (0.01, 0.0, -3.0)),
])
def test_constructor_adapter_and_display_round_trip(create, entry, display, expected):
    field = create(entry)
    assert isinstance(field, kit.FormattedLineEdit)
    assert field.text() == display and field.value() == expected
    assert field.isValid() and not field.isInvalid() and field.hasAcceptableInput()
    field.clear()
    assert field.isValid() and field.value() is None
    adapter = kit.value_adapter(field)
    changes = QSignalSpy(adapter.changed)
    adapter.write(entry, notify=False)
    assert not changes and adapter.read() == display
    field.setText(display)
    assert not changes and field.value() == expected


@pytest.mark.parametrize(("create", "bad", "entry", "display"), [
    (kit.TimeLineEdit, "24:00", "1430", "14:30:00"),
    (kit.DurationLineEdit, "1s1h", "1h30", "01:30:00"),
    (kit.ExpressionLineEdit, "1/0", "2^10", "1024"),
    (kit.QuantityLineEdit, "2 kg", "1s", "1000 ms"),
    (kit.RangeListLineEdit, "1:5:0", "1-3", "[1, 2, 3]"),
    (kit.VectorLineEdit, "1,,2", "1;2", "(1, 2)"),
])
def test_bad_entry_then_enter_and_tab(app, create, bad, entry, display):
    form = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(form)
    field = create(parent=form)
    layout.addWidget(field)
    layout.addWidget(QtWidgets.QLineEdit())
    form.show()
    field.setFocus()
    app.processEvents()
    try:
        finished = []
        field.editingFinished.connect(lambda: finished.append(field.text()))
        pressed = QSignalSpy(field.returnPressed)
        QTest.keyClicks(field, bad)
        assert not field.isValid() and not field.isInvalid()
        QTest.keyClick(field, Qt.Key.Key_Return)
        assert field.isInvalid() and field.text() == bad and field.value() is None
        assert not finished and not pressed
        field.selectAll()
        QTest.keyClicks(field, entry)
        assert field.text() == entry and not field.isInvalid()
        QTest.keyClick(field, Qt.Key.Key_Return)
        assert finished == [display] and len(pressed) == 1
        field.selectAll()
        field.insert(entry)
        QTest.keyClick(field, Qt.Key.Key_Tab)
        assert finished == [display, display] and len(pressed) == 1
        assert not field.hasFocus() and field.text() == display
    finally:
        form.close()
        form.deleteLater()


@pytest.mark.parametrize(("create", "entries"), [
    (kit.TimeLineEdit, ["2360", "9:0:60", "12:30 PM", "-1", "1234567"]),
    (kit.DurationLineEdit, ["1h2h", "1:60", "1.2ms", "-1s", "1minute", "1 2"]),
    (kit.ExpressionLineEdit, ["sqrt(-1)", "1/0", "2^99999999", "1e999", "1+" * 200,
                              "open(1)", "pi.real", "x", "0 or 1", "True", "print(2)"]),
    (kit.QuantityLineEdit, ["5mm", "1 hz", "1e999s", "1+2", "NaN"]),
    (kit.RangeListLineEdit, ["1:3:0", "1,,5", "1-999999999999", "1-10000,42", "1.5", "1-"]),
    (kit.VectorLineEdit, ["(1,2]", "1,2,", "nan, 2", "1, 2e999", "()"]),
])
def test_bad_input_is_never_silently_discarded(create, entries):
    field = create()
    for entry in entries:
        field.setText(entry)
        assert field.text() == entry and field.isInvalid() and field.value() is None
        field.clear()
        assert field.isValid() and not field.isInvalid()


@pytest.mark.parametrize(("entry", "unit", "display"), [
    ("2kHz", "Hz", "2000 Hz"), ("500mm", "m", "0.5 m"), ("2.5kg", "g", "2500 g"),
    ("1mA", "µA", "1000 µA"), ("0.1 V", "mV", "100 mV"), ("120min", "h", "2 h"),
])
def test_unit_conversion(entry, unit, display):
    field = kit.QuantityLineEdit(entry, target_unit=unit)
    assert field.targetUnit() == unit and field.text() == display


def test_changing_unit_converts_the_measurement():
    field = kit.QuantityLineEdit("2.5s")
    field.setTargetUnit("s")
    assert field.text() == "2.5 s" and field.value() == 2.5 and field.placeholderText() == "s"
    with pytest.raises(ValueError):
        field.setTargetUnit("kg")
    assert field.targetUnit() == "s" and field.value() == 2.5
    field.clear()
    field.setTargetUnit("kg")
    assert field.targetUnit() == "kg" and not field.text()
    field.insert("1.5")
    field.setTargetUnit("g")
    assert field.text() == "1500 g"
    field.setText("1e308 g")
    with pytest.raises(ValueError):
        field.setTargetUnit("mg")
    assert field.targetUnit() == "g" and field.value() == 1e308


def test_precision_dimensions_and_long_selections():
    assert kit.ExpressionLineEdit("pi", decimals=5).text() == "3.14159"
    vector = kit.VectorLineEdit("1,2", dimensions=3)
    assert vector.isInvalid()
    vector.setText("1,2,3")
    assert vector.value() == (1, 2, 3)
    selection = kit.RangeListLineEdit("1-10000")
    assert selection.text() == "1-10000"
    assert selection.value() == list(range(1, 10001))
    with pytest.raises(ValueError):
        kit.ExpressionLineEdit(decimals=-1)
    with pytest.raises(ValueError):
        kit.VectorLineEdit(dimensions=0)
    with pytest.raises(ValueError):
        kit.QuantityLineEdit(target_unit="unknown")


def test_custom_field_can_reuse_commit_behavior():
    class CodeEdit(kit.FormattedLineEdit[str]):
        def parseText(self, text):
            if not text.isalpha():
                raise ValueError("Expected letters")
            return text.upper(), text.upper()

    field = CodeEdit()
    field.setPlaceholderText("Code")
    assert field.placeholderText() == "Code"
    QTest.keyClicks(field, " ab ")
    assert field.text() == " ab " and field.value() == "AB"
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert field.text() == "AB"
    field.setText("123")
    assert field.isInvalid()
