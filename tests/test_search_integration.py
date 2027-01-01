"""Public search controls in an ordinary form, with real keyboard and mouse events."""
from __future__ import annotations

import os

import pytest
from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import IconButton, RegexLineEdit, SearchableComboBox

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def form(app):
    panel = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(panel)
    combo = SearchableComboBox(selection_only=True, empty_index=0)
    combo.addItem("All issuers", None)
    combo.addItem("Cabinet Lenoir", 42)
    combo.addItem("Rivage", 0)
    other = QtWidgets.QLineEdit()
    layout.addWidget(combo)
    layout.addWidget(other)
    panel.show()
    combo.setFocus()
    app.processEvents()
    yield combo, other
    panel.close()
    panel.deleteLater()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


@pytest.mark.parametrize("method", ["keyboard", "mouse", "exact"])
def test_accept_reject_clear_and_reload(form, app, method):
    combo, other = form
    assert combo.isSelectionOnly() and combo.emptyIndex() == 0
    commits = QSignalSpy(combo.selectionCommitted)
    searches = []
    combo.selectionCommitted.connect(lambda index: searches.append(combo.itemData(index)))
    editor = combo.lineEdit()
    editor.selectAll()
    QTest.keyClicks(editor, "Cabinet Lenoir" if method == "exact" else "cab")
    app.processEvents()
    popup = combo.completer().popup()
    assert popup.isVisible() and not searches
    if method == "mouse":
        rect = popup.visualRect(popup.model().index(0, 0))
        QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
    else:
        if method == "keyboard":
            QTest.keyClick(popup, Qt.Key.Key_Down)
        QTest.keyClick(popup, Qt.Key.Key_Return)
    other.setFocus()
    app.processEvents()
    assert combo.currentText() == "Cabinet Lenoir"
    assert list(commits) == [[1]] and searches == [42]

    editor.setFocus()
    editor.selectAll()
    QTest.keyClicks(editor, "unknown")
    QTest.keyClick(editor, Qt.Key.Key_Return)
    assert combo.currentText() == "Cabinet Lenoir" and searches == [42]

    QTest.keyClick(editor, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(editor, Qt.Key.Key_Backspace)
    QTest.keyClick(editor, Qt.Key.Key_Return)
    other.setFocus()
    app.processEvents()
    assert combo.currentIndex() == 0 and combo.currentText() == "All issuers"
    assert list(commits) == [[1], [0]] and searches == [42, None]

    # Offscreen Qt can leave the hidden completion popup as activeWindow().
    combo.window().activateWindow()
    app.processEvents()
    editor.setFocus()
    assert combo.hasFocus()
    combo.setCurrentText("Rivage")
    assert combo.currentData() == 0
    other.setFocus()
    app.processEvents()
    assert combo.currentData() == 0
    editor.setFocus()
    combo.setCurrentIndex(-1)
    other.setFocus()
    assert combo.currentIndex() == -1
    combo.clear()
    combo.addItems(["All issuers", "New"])
    combo.setCurrentIndex(1)
    assert searches == [42, None]


@pytest.mark.parametrize("text, expected", [("cab", 0), ("unknown", 0), ("Cabinet Lenoir", 1)])
def test_focus_loss_resolves_even_an_open_popup(form, app, text, expected):
    combo, other = form
    commits = QSignalSpy(combo.selectionCommitted)
    combo.lineEdit().selectAll()
    QTest.keyClicks(combo, text)
    app.processEvents()
    if not combo.completer().popup().isVisible():
        combo.window().activateWindow()
        app.processEvents()
    other.setFocus()
    app.processEvents()
    assert other.hasFocus()
    assert not combo.completer().popup().isVisible()
    assert combo.currentText() == combo.itemText(expected)
    assert list(commits) == ([[1]] if expected else [])


def test_highlighting_without_accepting_is_not_a_commit(form, app):
    combo, other = form
    commits = QSignalSpy(combo.selectionCommitted)
    combo.lineEdit().selectAll()
    QTest.keyClicks(combo, "cab")
    app.processEvents()
    QTest.keyClick(combo.completer().popup(), Qt.Key.Key_Down)
    other.setFocus()
    app.processEvents()
    assert combo.currentIndex() == 0 and combo.currentText() == "All issuers"
    assert not list(commits)


def test_removed_completer_and_noneditable_model_refresh(form, app):
    combo, other = form
    commits = QSignalSpy(combo.selectionCommitted)
    combo.setCompleter(None)
    combo.lineEdit().selectAll()
    QTest.keyClicks(combo, "unknown")
    other.setFocus()
    app.processEvents()
    assert combo.currentText() == "All issuers"
    combo.setFocus()
    combo.setEditable(False)
    combo.setModel(QtCore.QStringListModel(["New", "List"], combo))
    combo.setModelColumn(0)
    other.setFocus()
    assert not list(commits)


@pytest.mark.parametrize("index", [-1, 2])
def test_user_clear_uses_the_configured_index(app, index):
    combo = SearchableComboBox(selection_only=True, empty_index=index)
    try:
        combo.addItems(["First", "Second", "All"])
        combo.setCurrentIndex(1)
        combo.show()
        combo.setFocus()
        app.processEvents()
        commits = QSignalSpy(combo.selectionCommitted)
        QTest.keyClick(combo, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(combo, Qt.Key.Key_Backspace)
        QTest.keyClick(combo, Qt.Key.Key_Return)
        assert list(commits) == [[index]]
        assert combo.currentIndex() == index
    finally:
        combo.close()
        combo.deleteLater()


def test_default_editable_combo_keeps_free_text(app):
    combo = SearchableComboBox()
    combo.addItem("Existing")
    combo.setEditText("Custom")
    QTest.keyClick(combo, Qt.Key.Key_Return)
    assert not combo.isSelectionOnly()
    assert combo.currentText() == "Custom"
    combo.deleteLater()


def test_filter_changes_once_after_validation_without_repeating_text_changes(app):
    field = RegexLineEdit()
    assert field.clearButton() is None and not field.isClearButtonEnabled()
    changes = QSignalSpy(field.filterChanged)
    texts = QSignalSpy(field.textChanged)
    states = []
    field.filterChanged.connect(lambda: states.append((field.text(), field.isValid(), field.compiledRegex())))
    field.setText("[")
    assert states == [("[", False, None)]
    field.setRegexEnabled(False)
    assert len(changes) == 2 and list(texts) == [["["]]
    assert states[-1][1] and states[-1][2].fullmatch("[")
    field.setCaseSensitivity(False)
    field.setMultiRegexEnabled(True)
    field.setRegexEnabled(True)
    assert len(changes) == 5 and not states[-1][1]
    field.setText("ONE;TWO")
    assert len(changes) == 6 and states[-1][2].fullmatch("two")
    field.setText("ONE;TWO")
    field.setMultiRegexEnabled(True)
    field.setTextWithoutValidation("silent")
    assert len(changes) == 6
    field.setForcedInvalid(True, reason="Check the query")
    field.setForcedInvalid(False)
    assert len(changes) == 8
    field.deleteLater()


def test_clear_action_inline_overflow_escape_and_focus(app):
    field = RegexLineEdit(multi_regex_enabled=True, clear_button=True)
    field.resize(380, field.sizeHint().height())
    field.show()
    try:
        editor = field.lineEdit()
        clear = field.clearButton()
        assert field.isClearButtonEnabled() and clear.isHidden()
        field.setTextWithoutValidation("silent")
        app.processEvents()
        assert clear.isVisible()
        changes = QSignalSpy(field.filterChanged)
        QTest.mouseClick(clear, Qt.MouseButton.LeftButton)
        app.processEvents()
        assert not field.text() and editor.hasFocus() and clear.isHidden()
        assert len(changes) == 1
        QTest.keyClicks(editor, "[")
        QTest.keyClick(editor, Qt.Key.Key_Escape)
        assert not field.text() and field.isValid() and len(changes) == 3

        field.setText("long-pattern-name[")
        field.resize(140, field.height())
        for _ in range(3):
            app.processEvents()
        assert clear.isHidden()
        actions = [b for b in editor.findChildren(IconButton) if b.isVisible()]
        warning = editor.findChild(IconButton, "kitInputError")
        assert warning.isVisible() and warning.x() > editor.cursorRect().x() >= 0
        assert all(editor.rect().contains(b.geometry()) for b in actions)
        assert editor.textMargins().right() == sum(b.width() + editor.layout().spacing() for b in actions)
        next(b for b in actions if b.toolTip() == "More options").click()
        menu = field.findChild(QtWidgets.QMenu)
        next(a for a in menu.actions() if a.text() == "Clear search").trigger()
        menu.close()
        assert field.isValid() and not field.text() and len(changes) == 5
        field.setClearButtonEnabled(False)
        assert field.clearButton() is None
    finally:
        field.close()
        field.deleteLater()
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
