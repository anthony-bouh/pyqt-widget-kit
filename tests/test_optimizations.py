"""Regression checks for the existing-widget optimization roadmap."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import (
    DynamicRowListWidget, EditableStringListWidget, FigureSettingsPanel, FileLineEdit,
    IconButton, MultiSelectComboBox, PillSelector, RegexLineEdit, ScatterFigureWidget,
    apply_theme, restore_theme,
)
from pyqt_widget_kit.composite import file_inputs
from pyqt_widget_kit._resources import _source_icon


@pytest.fixture(scope="module", autouse=True)
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def settle(app):
    for _ in range(5):
        app.processEvents()
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


@pytest.fixture
def show(app):
    widgets = []

    def display(widget, width=320, height=150):
        widgets.append(widget)
        widget.resize(width, height)
        widget.show()
        settle(app)
        return widget

    yield display
    for widget in widgets:
        widget.close()
        widget.deleteLater()
    settle(app)
    restore_theme(app)


def test_scatter_rename_keeps_pending_points_and_prevents_merges(show):
    figure = show(ScatterFigureWidget())
    figure.set_update_interval(10000)
    figure.add_points([0], [1], series_name="Before")
    figure.queue_points([2], [3], series_name="Before")
    figure.update_curve("Before", name="After")
    figure.flush_points()
    assert figure.series_names() == ["After"]
    assert figure.curves[0].xData.tolist() == [0, 2]
    assert [point["series"] for point in figure.curves[0].opts["data"]] == ["After", "After"]
    figure.queue_points([4], [5], series_name="Other")
    with pytest.raises(ValueError):
        figure.update_curve("After", name="Other")
    figure.flush_points()
    assert figure.series_names() == ["After", "Other"]


def test_point_limit_preserves_sample_identity_and_trims_queue(show):
    figure = show(ScatterFigureWidget(max_points=3))
    figure.set_update_interval(10000)
    assert figure.add_points([1, 2, 3], [1, 2, 3], metadata=[{"id": i} for i in range(3)]) == [0, 1, 2]
    clicked = figure.scatter_items[0]
    figure._on_point_clicked(clicked, [clicked.points()[0]])
    figure.select_points_in_rect(1, 2, 1, 2)
    changes = QSignalSpy(figure.pointsSelected)
    assert figure.add_points([1], [1], metadata=[{"id": 3}]) == [2]
    assert not figure.highlight.isVisible()
    assert [(p["index"], p["id"]) for p in changes[0][0]] == [(0, 1)]
    for samples in ([4, 5], [6], [7, 8]):
        figure.queue_points(samples, samples, metadata=[{"id": i} for i in samples])
    assert len(figure._pending["Series"].metadata) == 3
    figure.flush_points()
    assert changes[len(changes) - 1][0] == []
    data = figure.points_in_rect(0, 10, 0, 10)
    assert [(p["index"], p["x"], p["metadata"]["id"]) for p in data] == [(0, 6, 6), (1, 7, 7), (2, 8, 8)]
    assert figure.add_points(range(5), range(5), series_name="B") == [0, 1, 2]
    assert figure.curves[1].yData.tolist() == [2, 3, 4]
    figure.update_curve("B", x=[1, 2, 3, 4], y=[5, 6, 7, 8])
    assert figure.curves[1].xData.tolist() == [2, 3, 4]
    assert figure.curves[0].yData.tolist() == [6, 7, 8]


@pytest.mark.parametrize("density", ["native", "compact", "comfortable"])
def test_narrow_form_keeps_caret_and_secondary_actions(app, show, density):
    apply_theme(app, theme="light", density=density)
    panel = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(panel)
    layout.setContentsMargins(0, 0, 0, 0)
    field = RegexLineEdit(multi_regex_enabled=True)
    layout.addWidget(field)
    show(panel, 140, 50)
    editor = field.lineEdit()
    field.setText("long-pattern-name[")
    settle(app)
    assert panel.width() == field.width() == 140
    assert field._error.isVisible() and field._button_regex.isVisible() and field._overflow.isVisible()
    assert 0 <= editor.cursorRect().x() < field._error.x()
    previous = field.isCaseSensitive()
    field._overflow.click()
    field._menu.actions()[0].trigger()
    field._menu.close()
    assert field.isCaseSensitive() != previous
    panel.resize(420, 50)
    settle(app)
    assert field._overflow.isHidden() and field._button_case.isVisible()
    assert field._button_case.isChecked() != previous


def test_pill_changes_preserve_buttons_and_keyboard_expansion(app, show):
    labels = [f"Sensor {i:03d}" for i in range(100)]
    box = show(MultiSelectComboBox(items=labels))
    box.selectAll()
    settle(app)
    buttons = dict(box.pills._pills)
    changes = QSignalSpy(box.selectionChanged)
    box.setSelectedItems(labels[1:])
    settle(app)
    assert all(box.pills._pills[name] is buttons[name] for name in labels[1:])
    assert len(changes) == 1 and changes[0][0] == labels[1:]
    more = box.pills.findChild(QtWidgets.QPushButton, "morePills")
    assert more.isVisible()
    hidden = sum(button.isHidden() for button in box.pills._pills.values())
    assert more.text() == f"+{hidden} more"
    assert len({b.y() for b in box.pills._pills.values() if b.isVisible()} | {more.y()}) == 2
    more.setFocus()
    QTest.keyClick(more, Qt.Key.Key_Space)
    settle(app)
    assert all(button.isVisible() for button in box.pills._pills.values())
    assert more.text() == "Show less"
    area = box._pill_area
    assert area.verticalScrollBar().maximum() > 0
    assert area.viewport().rect().contains(more.mapTo(area.viewport(), more.rect().center()))
    area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
    settle(app)
    last = box.pills._pills[labels[-1]]
    assert area.viewport().rect().contains(last.mapTo(area.viewport(), last.rect().center()))
    QTest.keyClick(more, Qt.Key.Key_Space)
    settle(app)
    assert more.text() == f"+{hidden} more"
    assert box.selectedItems() == labels[1:] and len(changes) == 1
    box.pills.setMaximumRows(None)
    settle(app)
    assert more.isHidden() and all(button.isVisible() for button in box.pills._pills.values())


def test_each_flow_line_is_mirrored_without_reordering(app, show):
    selector = PillSelector()
    labels = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"]
    selector.set_pills(labels)
    selector.set_selected_pills(labels)
    show(selector, 200)
    left = [b.geometry() for b in selector._pills.values()]
    assert len({r.y() for r in left}) > 1
    selector.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    settle(app)
    for rect, button in zip(left, selector._pills.values()):
        assert rect.x() == selector.width() - button.x() - button.width()
        assert rect.y() == button.y()
    assert selector.selected_pills() == labels


def test_file_typing_reuses_icons_and_validates_on_submission(app, show, monkeypatch):
    field = show(FileLineEdit(), 320, 40)
    calls, checks = [], []
    original = field._icon.set_source
    validate = file_inputs.file_error
    monkeypatch.setattr(field._icon, "set_source", lambda path: calls.append(path) or original(path))
    monkeypatch.setattr(file_inputs, "file_error", lambda *args: checks.append(args[0]) or validate(*args))
    editor = field.lineEdit()
    QTest.keyClicks(editor, "readings.csv")
    assert not checks and len(calls) == 2
    QTest.keyClick(editor, Qt.Key.Key_Return)
    assert checks == ["readings.csv"] and not field.isValid()
    QTest.keyClicks(editor, "a")
    field.setText(__file__)
    assert field.isValid() and not field._debounce.isActive()
    QTest.keyClicks(editor, "zzz")
    QTest.qWait(field._debounce.interval() + 70)
    assert not field.isValid() and checks[-1] == __file__ + "zzz"


def test_icons_follow_palette_state_and_resolution(app, show):
    apply_theme(app, theme="light", density="compact")
    file = show(FileLineEdit(text="file.csv", mode="save"))
    button = show(IconButton("svg/folder.svg"))
    assert _source_icon("svg/folder.svg").cacheKey() == _source_icon("svg/folder.svg").cacheKey()
    light = button.icon().pixmap(16, 16).toImage()
    colored = file._icon.pixmap().toImage()
    apply_theme(app, theme="dark", density="compact")
    settle(app)
    dark = button.icon().pixmap(16, 16).toImage()
    assert dark != light and colored != file._icon.pixmap().toImage()
    assert button.icon().pixmap(16, 16, QtGui.QIcon.Mode.Disabled).toImage() != dark
    assert button.icon().pixmap(QtCore.QSize(16, 16), 2.0).width() == 32


def test_grid_switches_wrap_together(app, show):
    figure = show(ScatterFigureWidget())
    settings = show(FigureSettingsPanel(figure), 255, 180)
    assert settings.grid_x_check.parent() == settings.grid_y_check.parent()
    assert settings.grid_x_check.y() == settings.grid_y_check.y()
    settings.grid_x_check.click()
    assert settings.grid_x_check.isChecked() == figure.current_settings()["show_grid_x"]


def test_string_rows_paint_on_demand_and_preserve_edits(app, show):
    rows = show(EditableStringListWidget())
    add = rows._empty.findChild(QtWidgets.QPushButton)
    assert add.isVisible() and add.text() == "Add row"
    add.click()
    settle(app)
    assert not add.isVisible()
    edit = app.focusWidget()
    assert isinstance(edit, QtWidgets.QLineEdit)
    QTest.keyClicks(edit, "edited")
    rows.setFocus()
    settle(app)
    for i in range(249):
        rows.addRow(str(i))
    rows.addRow("first", row=0)
    settle(app)
    assert rows.to_list()[:3] == ["first", "edited", "0"]
    assert rows.to_list()[-1] == "248"
    assert len(rows.findChildren(QtWidgets.QLineEdit)) == 1
    assert len(rows.findChildren(QtWidgets.QGraphicsOpacityEffect)) == 2
    point = rows.visualItemRect(rows.item(2)).center()
    QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=point)
    settle(app)
    assert isinstance(app.focusWidget(), QtWidgets.QLineEdit)
    assert app.focusWidget().text() == "0"


@pytest.mark.parametrize("kind", ["string", "dynamic", "lazy"])
def test_row_undo_redo_and_keyboard_focus(app, show, kind):
    if kind == "string":
        rows = EditableStringListWidget()
        rows.addRow("A")
        rows.addRow("B")
        rows.addRow("C", row=0)
    else:
        rows = DynamicRowListWidget(lambda: [QtWidgets.QLineEdit()], lazy=kind == "lazy")
        rows.from_list([["A"]])
        rows.addRow()
        rows.set_row_values(1, ["B"])
        rows.addRow(row=0)
        rows.set_row_values(0, ["C"])

    def values():
        return rows.to_list() if kind == "string" else [entry[0] for entry in rows.to_list()]

    show(rows)
    assert values() == ["C", "A", "B"]
    editor = rows.itemWidget(rows.item(0)).editors[0]
    editor.setFocus()
    QTest.keyClick(editor, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    settle(app)
    assert editor.hasFocus() and values() == ["A", "C", "B"]
    QTest.keyClicks(editor, "!")
    QTest.keySequence(editor, QtGui.QKeySequence(QtGui.QKeySequence.StandardKey.Undo))
    assert values() == ["A", "C", "B"]
    editor.setText("changed")
    rows.remove(rows.item(1))
    settle(app)
    assert values() == ["A", "B"]
    rows.setFocus()
    QTest.keySequence(rows, QtGui.QKeySequence(QtGui.QKeySequence.StandardKey.Undo))
    assert values() == ["A", "changed", "B"]
    rows.undo()
    assert values() == ["changed", "A", "B"]
    rows.redo()
    rows.redo()
    assert values() == ["A", "B"]
    rows.undo()
    assert rows.model().moveRow(QtCore.QModelIndex(), 0, QtCore.QModelIndex(), 3)
    assert values() == ["changed", "B", "A"]
    rows.undo()
    assert values() == ["A", "changed", "B"]
    rows.clear()
    rows.undo()
    assert rows.count() == 0


def test_lazy_dynamic_rows_scroll_duplicate_and_validate_before_replace(app, show):
    rows = DynamicRowListWidget(lambda: [QtWidgets.QLineEdit(), QtWidgets.QSpinBox()], lazy=True)
    data = [[str(i), i] for i in range(100)]
    rows.from_list(data)
    assert rows.to_list() == data and len(rows.findChildren(QtWidgets.QSpinBox)) == 1
    show(rows)
    assert 1 < len(rows.findChildren(QtWidgets.QSpinBox)) < 12
    first = rows.model().index(0, 0)
    rows.set_row_values(50, ["offscreen"])
    assert rows.indexWidget(rows.model().index(50, 0)) is None
    assert rows.to_list()[50] == ["offscreen", 50]
    rows.indexWidget(first).editors[0].setText("edited")
    rows.setFocus()
    rows.scrollToBottom()
    settle(app)
    assert rows.indexWidget(first) is None
    last = rows.indexWidget(rows.model().index(99, 0))
    assert last.editors[1].value() == 99
    rows.duplicate(rows.item(0))
    settle(app)
    assert rows.to_list()[:2] == [["edited", 0], ["edited", 0]]
    with pytest.raises(ValueError):
        rows.from_list([["new", 1], ["invalid", 1000]])
    assert rows.count() == 101
    rows.scrollToTop()
    settle(app)
    assert rows.indexWidget(first).editors[0].text() == "edited"
    assert len(rows.findChildren(QtWidgets.QSpinBox)) < 12


@pytest.mark.parametrize("limit", [0, -1, 0.5, True])
def test_invalid_point_limits(limit):
    with pytest.raises(ValueError):
        ScatterFigureWidget(max_points=limit)


def test_drag_handle_is_in_the_right_row_on_first_access(app, show):
    rows = EditableStringListWidget()
    rows.addRow("one")
    rows.addRow("two")
    show(rows)
    row = rows.itemWidget(rows.item(1))
    handle = row.handle
    point = handle.mapTo(rows.viewport(), handle.rect().center())
    QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=point)
    assert rows.currentRow() == 1 and rows.currentItem().isSelected()


def test_lazy_nested_values_are_independent(app, show):
    rows = DynamicRowListWidget(lambda: [MultiSelectComboBox(items=["A", "B"])], lazy=True)
    rows.from_list([[["A"]]])
    rows.duplicate(rows.item(0))
    values = rows.to_list()
    values[0][0].append("B")
    assert rows.to_list() == [[["A"]], [["A"]]]
    show(rows)
    settle(app)
    assert rows.to_list() == [[["A"]], [["A"]]]
