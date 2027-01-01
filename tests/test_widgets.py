import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import QModelIndex, QSignalBlocker, Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import (
    DynamicRowListWidget,
    EditableStringListWidget,
    FileLineEdit,
    HistoryComboBox,
    IconButton,
    PillButton,
    PillSelector,
    RegexLineEdit,
    SearchableComboBox,
    StringFilterLineEdit,
)
from pyqt_widget_kit._resources import _resource_path
from pyqt_widget_kit.theme import _widget_stylesheet


@pytest.fixture(scope="module", autouse=True)
def qapp():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _row_fields():
    combo = QtWidgets.QComboBox()
    combo.addItems(["A", "B"])
    return [
        QtWidgets.QLineEdit(), combo, QtWidgets.QSpinBox(),
        QtWidgets.QDoubleSpinBox(), QtWidgets.QCheckBox(),
    ]


def test_mixed_row_round_trip_and_duplicate(qapp):
    rows = DynamicRowListWidget(_row_fields)
    original = [["first", "B", 3, 1.25, True], ["second", "A", 5, 2.5, False]]
    rows.from_list(original)
    rows.from_list(rows.to_list())
    assert rows.to_list() == original
    rows.resize(550, 170)
    rows.show()
    qapp.processEvents()
    button = rows.itemWidget(rows.item(0)).findChild(QtWidgets.QPushButton, "dupButton")
    button.setFocus()
    qapp.processEvents()
    assert button.graphicsEffect().opacity() == 1
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    assert rows.to_list() == [original[0], *original]
    rows.set_row_values(1, ["copy", "A", 7])
    assert rows.to_list()[1] == ["copy", "A", 7, 1.25, True]
    assert rows.to_list()[0] == original[0]
    rows.close()


@pytest.mark.parametrize("bad_row", [
    ["missing fields"], ["a", "C", 1, 0, True], ["a", "B", 1.5, 0, False],
    ["a", "B", 100, 0, True], ["a", "B", 2, float("nan"), True], None,
])
def test_invalid_restore_keeps_existing_editors(bad_row):
    rows = DynamicRowListWidget(_row_fields)
    original = [["keep", "B", 3, 1.25, True]]
    rows.from_list(original)
    editor = rows.itemWidget(rows.item(0))
    with pytest.raises((ValueError, TypeError)):
        rows.from_list([["new", "A", 2, 1.5, False], bad_row])
    assert rows.itemWidget(rows.item(0)) is editor
    assert rows.to_list() == original


def test_row_actions_still_target_moved_editor():
    rows = EditableStringListWidget()
    rows.addRow("one")
    rows.addRow("two")
    row = rows.itemWidget(rows.item(0))
    assert rows.model().moveRow(QModelIndex(), 0, QModelIndex(), 2)
    row.findChild(QtWidgets.QPushButton, "dupButton").click()
    assert rows.to_list() == ["two", "one", "one"]
    row.findChild(QtWidgets.QLineEdit).setText("edited")
    row.findChild(QtWidgets.QPushButton, "binButton").click()
    assert rows.to_list() == ["two", "one"]


def test_row_sizes_follow_font_and_viewport(qapp):
    rows = EditableStringListWidget()
    rows.resize(380, 65)
    for text in ("one", "two", "three"):
        rows.addRow(text)
    rows.show()
    qapp.processEvents()
    row = rows.itemWidget(rows.item(0))
    edit = row.findChild(QtWidgets.QLineEdit)
    font = QtGui.QFont(edit.font())
    font.setPointSize(20)
    edit.setFont(font)
    for _ in range(3):
        qapp.processEvents()
    assert edit.height() >= edit.sizeHint().height()
    assert row.height() >= row.sizeHint().height()
    assert row.width() <= rows.viewport().width()
    rows.close()


def test_filter_changes_expose_current_conditions_and_validity():
    field = StringFilterLineEdit()
    seen = []
    field.textChanged.connect(
        lambda text: seen.append((text, field.isValid(), len(field.conditions()), field.matches({"x": 2})))
    )
    for text in ("x>3", "x>1", "x>=", "x==", "x!=", "broken", ""):
        field.setText(text)
    assert seen == [
        ("x>3", True, 1, False), ("x>1", True, 1, True),
        ("x>=", False, 0, False), ("x==", False, 0, False),
        ("x!=", False, 0, False), ("broken", False, 0, False),
        ("", True, 0, True),
    ]
    field.setText("broken")
    field.setFilterEnabled(False)
    assert field.isValid() and field.matches({})
    field.setFilterEnabled(True)
    assert field.isInvalid() and not field.matches({})
    field.setRegexEnabled(True)
    field.setText("name==a{99999999999}")
    assert field.isInvalid() and not field.matches({"name": "aaa"})


def test_string_filter_notifies_once_after_text_and_mode_changes():
    field = StringFilterLineEdit()
    texts = QSignalSpy(field.textChanged)
    states = []
    field.filterChanged.connect(lambda: states.append((field.text(), field.isValid(), len(field.conditions()))))
    field.setText("name==[")
    field.setRegexEnabled(False)
    field.setFilterEnabled(False)
    field.setFilterEnabled(False)
    assert states == [("name==[", False, 0), ("name==[", True, 1), ("name==[", True, 0)]
    assert list(texts) == [["name==["]]


def test_dynamic_rows_share_form_value_semantics():
    rows = DynamicRowListWidget(lambda: [
        QtWidgets.QPlainTextEdit(), QtWidgets.QTextEdit(), QtWidgets.QCheckBox(),
    ])
    values = [["one", "two", True]]
    rows.from_list(values)
    assert rows.to_list() == values
    choices = DynamicRowListWidget(_row_fields)
    for index in (0, 1):
        with pytest.raises(TypeError, match="combo label"):
            choices.from_list([["label", index, 0, 0.0, False]])


def test_regex_checks_combined_pattern_before_notifying_listeners():
    field = RegexLineEdit(multi_regex_enabled=True)
    states = []
    field.textChanged.connect(lambda _: states.append((field.isValid(), field.compiledRegex() is not None)))
    for text in ("[", "a{99999999999}", "(?P<a>x);(?P<a>y)", "foo;bar"):
        field.setText(text)
    assert states == [(False, False)] * 3 + [(True, True)]
    assert field.compiledRegex().fullmatch("bar")
    field.setForcedInvalid(True, reason="Unavailable")
    assert field.isInvalid() and field.property("invalid")
    assert field.lineEdit().accessibleDescription() == "Unavailable"
    warning = field.findChild(IconButton, "kitInputError")
    assert not warning.isHidden()
    assert warning.toolTip() == warning.accessibleName() == "Unavailable"
    field.setForcedInvalid(False)
    assert field.isValid() and not field.property("invalid")
    assert warning.isHidden()


@pytest.mark.parametrize("factory,invalid", [
    (lambda: FileLineEdit(extensions="csv"), "data.png"),
    (RegexLineEdit, "["),
    (StringFilterLineEdit, "count>="),
])
def test_invalid_input_shows_clickable_diamond(factory, invalid, monkeypatch):
    field = factory()
    warning = field.findChild(IconButton, "kitInputError")
    assert warning.isHidden()
    field.setText(invalid)
    assert not warning.isHidden()
    expected = QtGui.QIcon(_resource_path("svg/diamond-exclamation.svg"))
    assert not expected.isNull()
    size = warning.iconSize()
    assert warning.icon().pixmap(size).mask().toImage() == expected.pixmap(size).mask().toImage()
    shown = []
    monkeypatch.setattr(QtWidgets.QToolTip, "showText", lambda pos, text, widget: shown.append(text))
    warning.click()
    assert shown == [warning.toolTip()] and shown[0]
    assert field.text() == invalid
    field.setText("")
    assert warning.isHidden()


def test_diamond_does_not_constrain_large_text(qapp):
    field = RegexLineEdit()
    field.setStyleSheet(_widget_stylesheet())
    editor = field.lineEdit()
    font = editor.font()
    font.setPointSize(20)
    editor.setFont(font)
    field.setText("[invalid")
    field.resize(400, 22)
    field.show()
    qapp.processEvents()
    assert editor.height() >= editor.minimumSizeHint().height()
    field.close()


@pytest.mark.parametrize("keyboard", [True, False])
def test_search_completion_activates_correct_entry_once(qapp, keyboard):
    box = SearchableComboBox()
    box.addItems(["alpha", "beta", "gamma"])
    box.show()
    box.setFocus()
    qapp.processEvents()
    box.lineEdit().selectAll()
    activated = QSignalSpy(box.activated)
    QTest.keyClicks(box, "et")
    qapp.processEvents()
    popup = box.completer().popup()
    assert popup.isVisible() and popup.model().rowCount() == 1
    if keyboard:
        QTest.keyClick(popup, Qt.Key.Key_Down)
        QTest.keyClick(popup, Qt.Key.Key_Return)
    else:
        pos = popup.visualRect(popup.model().index(0, 0)).center()
        QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton, pos=pos)
    assert list(activated) == [[1]]
    assert box.currentText() == "beta" and box.count() == 3
    box.close()


def test_history_arrows_return_to_the_draft():
    box = HistoryComboBox()
    box.set_history(["newest", "middle", "oldest"])
    box.setEditText("draft")
    values = []
    for key in [Qt.Key.Key_Up] * 3 + [Qt.Key.Key_Down] * 3:
        QTest.keyClick(box, key)
        values.append(box.currentText())
    assert values == ["newest", "middle", "oldest", "middle", "newest", "draft"]
    submitted = QSignalSpy(box.historySubmitted)
    QTest.keyClick(box, Qt.Key.Key_Return)
    assert list(submitted) == [["draft"]]


def test_single_pill_selection_emits_once_and_respects_outer_blocker():
    selector = PillSelector()
    selector.set_pills(["a", "b", "c"])
    selector.set_selection_mode("single")
    changes = QSignalSpy(selector.selectionChanged)
    selector.set_selected_pills(["b"])
    selector.set_selected_pills(["b"])
    with QSignalBlocker(selector):
        selector.set_selected_pills(["a"])
        assert selector.signalsBlocked()
    assert selector.selected_pills() == ["a"]
    selector.set_selected_pills(["c"])
    assert list(changes) == [[["b"]], [["c"]]]

    pill = PillButton("one")
    pill.setChecked(True)
    pill.click()
    assert not pill.isChecked()
