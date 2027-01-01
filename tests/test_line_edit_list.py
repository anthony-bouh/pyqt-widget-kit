"""Interaction and sizing of application-managed settings lists."""

import os
import weakref

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import AddButton, LineEditListWidget, apply_theme, restore_theme


def settle(app):
    for _ in range(6):
        app.processEvents()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


@pytest.fixture
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def show(app):
    widgets = []

    def create(**options):
        rows = LineEditListWidget(**options)
        widgets.append(rows)
        rows.resize(450, 160)
        rows.show()
        settle(app)
        return rows

    yield create
    for rows in widgets:
        rows.close()
        rows.deleteLater()
    settle(app)
    restore_theme(app)


def action_point(rows, index, name):
    rect = rows.visualItemRect(rows.item(index))
    button = rows._layout_row(rect.size())._actions[name]
    return rect.topLeft() + button.geometry().center()


def test_host_manages_insertion_even_when_empty(app, show):
    rows = show()
    assert rows.findChild(AddButton) is None
    assert not rows._empty.findChildren(QtWidgets.QAbstractButton)
    assert rows._empty.isVisible()
    rows.addAndEditRow()
    settle(app)
    editor = app.focusWidget()
    assert isinstance(editor, QtWidgets.QLineEdit)
    QTest.keyClicks(editor, "**/.svn")
    assert rows.to_list() == ["**/.svn"]
    QTest.keyClick(editor, Qt.Key.Key_Escape)
    settle(app)
    assert rows.to_list() == [] and rows._empty.isVisible()
    rows.addAndEditRow()
    QTest.keyClicks(app.focusWidget(), "**/.hg")
    QTest.keyClick(app.focusWidget(), Qt.Key.Key_Return)
    settle(app)
    assert rows.to_list() == ["**/.hg"]
    assert rows.indexWidget(rows.currentIndex()) is None
    rows.addRow("**/.svn", row=0)
    assert rows.to_list() == ["**/.svn", "**/.hg"]


def test_settings_actions_and_keyboard_editing(app, show):
    rows = show(items=["a", "b"], actions=("duplicate", "edit", "delete"))
    assert rows._prototype.handle.isHidden()
    point = rows.visualItemRect(rows.item(1)).center()
    QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=point)
    assert rows.currentRow() == 1 and rows.indexWidget(rows.currentIndex()) is None
    duplicate, edit, delete = [action_point(rows, 1, name) for name in ("duplicate", "edit", "delete")]
    assert point.x() < duplicate.x() < edit.x() < delete.x()
    QTest.mousePress(rows.viewport(), Qt.MouseButton.LeftButton, pos=delete)
    QTest.mouseRelease(rows.viewport(), Qt.MouseButton.LeftButton, pos=point)
    assert rows.to_list() == ["a", "b"]
    QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=edit)
    assert app.focusWidget().selectedText() == "b"
    QTest.keyClicks(app.focusWidget(), "discard")
    QTest.keyClick(app.focusWidget(), Qt.Key.Key_Escape)
    settle(app)
    assert rows.to_list() == ["a", "b"]
    QTest.mouseDClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=point)
    QTest.keyClicks(app.focusWidget(), "changed")
    QTest.keyClick(app.focusWidget(), Qt.Key.Key_Return)
    settle(app)
    assert rows.to_list() == ["a", "changed"]
    QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=duplicate)
    assert rows.to_list() == ["a", "changed", "changed"]
    QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=delete)
    assert rows.to_list() == ["a", "changed"]
    rows.undo()
    QTest.keyClick(rows, Qt.Key.Key_F2)
    assert isinstance(app.focusWidget(), QtWidgets.QLineEdit)
    assert rows.to_list() == ["a", "changed", "changed"]


def test_read_only_blocks_mutations_and_preserves_configuration(app, show):
    rows = show(items=["a", "b"], reorderable=True)
    edit = rows.lineEdit(0)
    rows.setCurrentRow(0)
    rows.setReadOnly(True)
    settle(app)
    row = rows.itemWidget(rows.item(0))
    assert rows.isReadOnly() and edit.isReadOnly()
    assert row.handle.isHidden() and all(button.isHidden() for button in row._actions.values())
    assert rows.dragDropMode() == rows.DragDropMode.NoDragDrop
    QTest.keyClicks(edit, "forbidden")
    QTest.keyClick(edit, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    rows.setFocus()
    QTest.keyClick(rows, Qt.Key.Key_Delete)
    QTest.keyClick(rows, Qt.Key.Key_F2)
    QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=action_point(rows, 1, "delete"))
    rows.addAndEditRow()
    assert rows.to_list() == ["a", "b"]
    assert rows.indexWidget(rows.model().index(1, 0)) is None
    rows.setReadOnly(False)
    assert rows.dragDropMode() == rows.DragDropMode.InternalMove and row.handle.isVisible()
    assert not edit.isReadOnly()
    edit.setFocus()
    QTest.keyClick(edit, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    assert rows.to_list() == ["b", "a"]
    row._actions["duplicate"].click()
    assert rows.to_list() == ["b", "a", "a"]
    row._actions["edit"].click()
    QTest.keyClicks(edit, "new")
    assert rows.to_list() == ["b", "new", "a"]
    rows.setReorderable(False)
    QTest.keyClick(edit, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
    assert rows.to_list() == ["b", "new", "a"] and row.handle.isHidden()
    row._actions["delete"].click()
    assert rows.to_list() == ["b", "a"]


def test_no_actions_and_single_click_edit(app, show):
    rows = show(items=["abc"], actions=())
    assert not rows._prototype._actions
    rows.setCurrentRow(0)
    QTest.keyClick(rows, Qt.Key.Key_Delete)
    assert rows.to_list() == ["abc"]
    point = rows.visualItemRect(rows.item(0)).center()
    QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=point)
    assert isinstance(app.focusWidget(), QtWidgets.QLineEdit)
    rows.setReadOnly(True)
    assert rows.indexWidget(rows.currentIndex()) is None


def test_changes_restores_and_row_methods(app, show):
    rows = show(read_only=True)
    changes = QSignalSpy(rows.valuesChanged)
    rows.from_list(["one", "two"])
    assert list(changes) == [[["one", "two"]]]
    with pytest.raises(TypeError):
        rows.from_list(["bad", 1])
    assert rows.to_list() == ["one", "two"]
    rows.setReadOnly(False)
    rows.setRowText(0, "edited")
    assert rows.rowText(0) == "edited"
    assert rows.indexWidget(rows.model().index(0, 0)) is None
    editor = rows.lineEdit(0)
    rows.duplicateRow(0)
    rows.moveRow(0, 2)
    assert rows.lineEdit(2) is editor
    rows.removeRow(1)
    assert list(changes)[1:] == [
        [["edited", "two"]], [["edited", "edited", "two"]],
        [["edited", "two", "edited"]], [["edited", "edited"]],
    ]
    rows.from_list(["replacement"])
    rows.undo()
    assert rows.to_list() == ["replacement"]
    with pytest.raises(IndexError):
        rows.lineEdit(1)


def test_read_only_can_copy_and_application_can_refresh(app, show):
    rows = show(items=["**/.svn"], read_only=True)
    rows.setCurrentRow(0)
    if app.platformName() == "offscreen":
        QTest.keySequence(rows, QtGui.QKeySequence(QtGui.QKeySequence.StandardKey.Copy))
        assert app.clipboard().text() == "**/.svn"
    edit = rows.lineEdit(0)
    assert edit.isReadOnly()
    rows.setRowText(0, "*.tmp")
    assert rows.rowText(0) == edit.text() == "*.tmp"
    rows.removeRow(0)
    assert rows.to_list() == [] and rows.findChild(AddButton) is None


def test_fit_tracks_rows_fonts_and_theme_or_restores_scrollbar(app, show):
    rows = show(items=["first", "second"])

    def check_fit():
        settle(app)
        assert rows.fitsToContents()
        assert rows.verticalScrollBar().maximum() == 0
        assert rows.visualItemRect(rows.item(rows.count() - 1)).bottom() + 1 == rows.viewport().height()

    check_fit()
    rows.duplicateRow(0)
    check_fit()
    rows.removeRow(0)
    check_fit()
    for density in ("dense", "comfortable", "compact"):
        apply_theme(app, theme="dark", density=density)
        check_fit()
    rows.hide()
    for density in ("dense", "comfortable"):
        apply_theme(app, theme="dark", density=density)
        settle(app)
    rows.show()
    check_fit()
    font = QtGui.QFont(rows.font())
    font.setPixelSize(28)
    rows.lineEdit(1).setFont(font)
    check_fit()
    rows.setFixedHeight(72)
    rows.from_list(str(i) for i in range(20))
    settle(app)
    assert not rows.fitsToContents()
    assert rows.height() == 72 and rows.verticalScrollBar().isVisible()
    rows.setFitToContents(True)
    check_fit()
    rows.setFitToContents(False)
    settle(app)
    assert rows.height() == 72 and rows.verticalScrollBar().isVisible()
    rows.setFitToContents(True)
    rows.clear()
    settle(app)
    assert rows._empty.isVisible() and rows.height() == rows.minimumSizeHint().height()


@pytest.mark.parametrize("actions", [("missing",), ("edit", "edit")])
def test_invalid_action_configuration(app, actions):
    with pytest.raises(ValueError):
        LineEditListWidget(actions=actions)


def test_shortcuts_release_closed_list_with_pending_resize(app):
    rows = LineEditListWidget(items=["a"], reorderable=True)
    rows.show()
    rows.editRow(0)
    rows.addRow("b")
    rows.close()
    owner = weakref.ref(rows)
    del rows
    assert owner() is None
    settle(app)
