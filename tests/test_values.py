"""Public form adapters must stay independent of model persistence."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtWidgets, sip
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import (
    DirectoryLineEdit, FileLineEdit, FloatSlider, LineEditListWidget, MultiSelectComboBox, OnOffButton,
    PillSelector, RangeSlider, RegexLineEdit, SearchableComboBox, StarRatingWidget,
    StringFilterLineEdit, ValueAdapter, value_adapter,
)


@pytest.fixture(scope="module", autouse=True)
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_large_form_silent_load_reset_and_disposal(app):
    events = []
    for _ in range(2):
        host = QtWidgets.QWidget()
        inputs = [QtWidgets.QSpinBox(host) for i in range(100)]
        fields = [value_adapter(widget) for widget in inputs]
        for i, adapter in enumerate(fields):
            assert value_adapter(inputs[i]) is adapter
            assert isinstance(adapter, ValueAdapter)
            adapter.changed.connect(lambda value, i=i: events.append((i, value)))
            adapter.write(i, notify=False)
        assert not events
        assert [field.read() for field in fields] == list(range(100))
        QTest.keyClick(inputs[42], QtCore.Qt.Key.Key_Up)
        assert events == [(42, 43)]
        events.clear()
        for field in fields:
            field.write(0, notify=False)
        assert not events
        host.deleteLater()
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        assert all(sip.isdeleted(field) for field in fields)


@pytest.mark.parametrize("create, value", [
    (QtWidgets.QLineEdit, "filename"),
    (QtWidgets.QPlainTextEdit, "two\nlines"),
    (QtWidgets.QTextEdit, "<plain text>"),
    (RegexLineEdit, "draft"),
    (StringFilterLineEdit, "example"),
    (DirectoryLineEdit, "logs"),
    (lambda: FileLineEdit(validation="external"), "archive.sqlite3"),
    (QtWidgets.QCheckBox, True),
    (OnOffButton, True),
    (QtWidgets.QSpinBox, 7),
    (QtWidgets.QDoubleSpinBox, 1.25),
    (StarRatingWidget, 3),
    (FloatSlider, 0.25),
    (RangeSlider, (12.0, 72.0)),
    (LineEditListWidget, ["**/.svn", "**/.hg"]),
    (lambda: MultiSelectComboBox(items=["A", "B"]), ["B"]),
])
def test_one_typed_notification_per_change(create, value):
    widget = create()
    field = value_adapter(widget)
    spy = QSignalSpy(field.changed)
    field.write(value)
    field.write(value)
    assert field.read() == value
    assert type(field.read()) is type(value)
    assert list(spy) == [[value]]


def test_silent_writes_preserve_regex_validation_and_widget_signals():
    regex = RegexLineEdit()
    field = value_adapter(regex)
    updates = QSignalSpy(field.changed)
    validity = QSignalSpy(regex.validityChanged)
    field.write("[", notify=False)
    assert not regex.isValid() and not updates
    regex.setText("")
    assert list(validity) == [[False], [True]]
    assert list(updates) == [[""]]


def test_combo_roles_preserve_item_identity_and_custom_text():
    box = SearchableComboBox()
    ids = [42, None, 0, "0", False, 7]
    for i, item_id in enumerate(ids):
        box.addItem(f"Choice {i}", item_id)
    data = value_adapter(box, role="data")
    label = value_adapter(box)
    spy = QSignalSpy(data.changed)
    for i, item_id in enumerate(ids):
        data.write(item_id)
        assert box.currentIndex() == i
        assert data.read() == item_id
        assert type(data.read()) is type(item_id)
        assert label.read() == f"Choice {i}"
    assert len(spy) == len(ids) - 1
    with pytest.raises(ValueError):
        data.write(1)
    assert data.read() == 7
    with pytest.raises(TypeError, match="combo label"):
        label.write(0)
    label.write("New entry")
    assert label.read() == "New entry"


def test_strict_combo_rejects_unknown_labels_and_loads_without_committing():
    box = SearchableComboBox(selection_only=True, empty_index=0)
    box.addItem("All", None)
    box.addItem("Cabinet Lenoir", 42)
    commits = QSignalSpy(box.selectionCommitted)
    field = value_adapter(box)
    changes = QSignalSpy(field.changed)
    field.write("Cabinet Lenoir", notify=False)
    assert box.currentData() == 42 and not changes
    with pytest.raises(ValueError, match="Unknown combo box value"):
        field.write("Missing")
    assert field.read() == "Cabinet Lenoir"
    field.write("")
    assert box.currentIndex() == 0 and list(changes) == [["All"]]
    assert not commits


def test_selection_values_and_connections_are_per_widget():
    left, right = PillSelector(), PillSelector()
    for widget in (left, right):
        widget.set_pills(["PDF", "EML"])
    a, b = value_adapter(left), value_adapter(right)
    notifications = QSignalSpy(a.changed)
    a.write(["EML"], notify=False)
    assert a.read() == ["EML"] and b.read() == []
    left.set_selected_pills(["PDF"])
    assert list(notifications) == [[["PDF"]]]
    b.write(["EML"])
    assert a.read() == ["PDF"]


def test_unsupported_field_or_role_fails_immediately():
    with pytest.raises(TypeError, match="QPushButton"):
        value_adapter(QtWidgets.QPushButton())
    with pytest.raises(TypeError, match="QComboBox"):
        value_adapter(QtWidgets.QLineEdit(), role="data")
    with pytest.raises(ValueError, match="role"):
        value_adapter(QtWidgets.QLineEdit(), role="index")
