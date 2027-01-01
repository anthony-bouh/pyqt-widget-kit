from __future__ import annotations

import os
import weakref
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import (
    AutoWidthComboBox, DeleteButton, DirectoryLineEdit, DynamicRowListWidget, FileLineEdit, FloatSlider,
    LineEditListWidget, MultiSelectComboBox, OnOffButton, PillButton, PillSelector, RangeSlider, RegexLineEdit,
    StringFilterLineEdit, apply_theme, restore_theme,
)
from pyqt_widget_kit._resources import _resource_path


@pytest.fixture(scope="module", autouse=True)
def qapp():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_auto_width_measures_insertions_and_tracks_model_changes(monkeypatch):
    box = AutoWidthComboBox()
    widths = []
    original = box.itemText

    def counted(index):
        widths.append(index)
        return original(index)

    monkeypatch.setattr(box, "itemText", counted)
    for i in range(50):
        box.addItem(str(i))
    assert len(widths) == 50
    before = box.minimumWidth()
    box.addItem("W" * 60)
    assert box.minimumWidth() > before
    box.removeItem(50)
    assert box.minimumWidth() == before
    model = QtCore.QStringListModel(["a", "extremely long entry"])
    box.setModel(model)
    assert box.minimumWidth() > before
    model.setData(model.index(1), "b")
    assert box.minimumWidth() == max(box.fontMetrics().horizontalAdvance(s) for s in ("a", "b")) + 40
    box.clear()
    assert box.minimumWidth() == 40


def test_pill_batch_scans_once_before_and_after(monkeypatch):
    selector = PillSelector()
    labels = [str(i) for i in range(100)]
    selector.set_pills(labels)
    scans = []
    original = selector.selected_pills

    def counted():
        scans.append(1)
        return original()

    monkeypatch.setattr(selector, "selected_pills", counted)
    events = QSignalSpy(selector.selectionChanged)
    selector.set_selected_pills(labels)
    selector.clear_all_pills()
    assert len(scans) <= 2
    assert list(events) == [[labels], [[]]]
    assert selector.layout().count() == 0


def test_open_and_save_file_validation_and_dialog_cancel(tmp_path, monkeypatch):
    file = tmp_path / "report.CSV"
    file.touch()
    field = FileLineEdit(extensions=["*.csv", ".h5"])
    events = []
    field.textChanged.connect(lambda text: events.append(field.isValid()))
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *args: (str(file), ""))
    field.browse()
    assert events == [True] and field.text() == str(file)
    assert field._icon.pixmap() is not None and not field._icon.pixmap().isNull()
    assert field._icon.pixmap().toImage() == QtGui.QIcon(_resource_path(
        "svg/file-icons/color/file-csv.svg"
    )).pixmap(field._icon.size(), field.devicePixelRatioF()).toImage()
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    field.browse()
    assert field.text() == str(file) and len(events) == 1
    field.setText(str(tmp_path / "other.csv"))
    assert not field.isValid() and events[-1] is False
    field.setMode("save")
    assert field.isValid()
    field.setText(str(tmp_path / "folder" / "report.csv"))
    assert not field.isValid()
    field.setExtensions("csv")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *args: (str(tmp_path / "data"), ""))
    field.browse()
    assert field.text() == str(tmp_path / "data.csv") and field.isValid()
    assert not Path(field.text()).exists()
    field.setText(str(tmp_path / "image.png"))
    assert not field.isValid() and field.lineEdit().accessibleDescription()
    field._clear_button.click()
    assert field.isValid() and field.text() == ""
    with pytest.raises(ValueError):
        field.setMode("invalid")


def test_file_drop_accepts_one_local_file_only(tmp_path):
    field = FileLineEdit()
    local = tmp_path / "unknown.abc"
    local.touch()
    url = QtCore.QUrl.fromLocalFile(str(local))
    for urls, expected in (
        ([url], True), ([url, url], False), ([QtCore.QUrl.fromLocalFile(str(tmp_path))], False),
        ([QtCore.QUrl("https://example.com/image.jpg")], False),
    ):
        data = QtCore.QMimeData()
        data.setUrls(urls)
        args = (Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        drag = QtGui.QDragEnterEvent(QPoint(2, 2), *args)
        field.dragEnterEvent(drag)
        assert drag.isAccepted() == expected
        drop = QtGui.QDropEvent(QtCore.QPointF(2, 2), *args)
        field.dropEvent(drop)
        assert drop.isAccepted() == expected
        assert Path(field.text()) == local and field.isValid()


def test_float_slider_sync_and_rounding(qapp):
    widget = FloatSlider(minimum=-1, maximum=1, value=-0.25, step=0.05, suffix=" V")
    widget.resize(370, 45)
    widget.show()
    qapp.processEvents()
    spy = QSignalSpy(widget.valueChanged)
    widget.spin_box.setValue(0.5)
    assert widget.value() == 0.5
    widget.setValue(0.5)
    QTest.keyClick(widget.slider, Qt.Key.Key_Left)
    assert widget.value() == pytest.approx(0.45)
    QTest.mouseClick(widget.slider, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    assert widget.value() == -1
    assert list(spy) == [[0.5], [0.45], [-1.0]]
    widget.setRange(0, 5)
    assert widget.value() == 0 and widget.spin_box.suffix() == " V"
    widget.setSingleStep(0.1)
    widget.setDecimals(1)
    widget.setValue(9)
    assert widget.value() == 5
    with pytest.raises(ValueError):
        widget.setRange(1, -1)
    with pytest.raises(ValueError):
        widget.setSingleStep(0)
    widget.close()


def test_range_slider_drag_keyboard_clamping_and_signals(qapp):
    widget = RangeSlider(minimum=0, maximum=10, values=(1, 4), decimals=1, step=0.5)
    widget.resize(450, 50)
    widget.show()
    qapp.processEvents()
    spy = QSignalSpy(widget.valuesChanged)
    widget.setValues(6, 9)
    widget.setValues(6, 9)
    assert list(spy) == [[6, 9]]
    with pytest.raises(ValueError):
        widget.setValues(8, 2)
    assert widget.values() == (6, 9)
    widget.lower_spin.setValue(10)
    assert widget.values() == (9, 9)
    widget.upper_spin.setValue(1)
    assert widget.values() == (9, 9)
    widget.setValues(0, 8)
    track = widget.slider
    end = QPoint(track.width() // 2, track.height() // 2)
    QTest.mousePress(track, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    QTest.mouseMove(track, end)
    QTest.mouseRelease(track, Qt.MouseButton.LeftButton, pos=end)
    assert widget.values() == (5, 8)
    QTest.keyClick(track, Qt.Key.Key_Space)
    QTest.keyClick(track, Qt.Key.Key_Right)
    assert widget.values() == (5, 8.5)
    widget.setRange(3, 4)
    assert widget.values() == (4, 4)
    widget.setRange(0, 8)
    qapp.processEvents()
    QTest.mousePress(track, Qt.MouseButton.LeftButton, pos=track.rect().center())
    QTest.mouseMove(track, QPoint(track.width() - 10, 10))
    QTest.mouseRelease(track, Qt.MouseButton.LeftButton, pos=QPoint(track.width() - 10, 10))
    assert widget.values() == (4, 8)
    widget.close()


def test_multi_select_filters_preserve_hidden_choices(qapp):
    box = MultiSelectComboBox(items=["A", "B", "Blue", "Green", "B"])
    assert box.count() == 4
    box.show()
    qapp.processEvents()
    events = QSignalSpy(box.selectionChanged)
    box.setSelectedItems(["Green"])
    QTest.keyClick(box.button, Qt.Key.Key_Down)
    qapp.processEvents()
    QTest.keyClicks(box.search, "b")
    box._all.click()
    assert box.selectedItems() == ["B", "Blue", "Green"]
    box._clear.click()
    assert box.selectedItems() == ["Green"]
    QTest.keyClick(box.search, Qt.Key.Key_Return)
    assert box.selectedItems() == ["B", "Green"] and box.popup.isVisible()
    box.search.setText("missing")
    assert box._empty.isVisible() and not box._all.isEnabled()
    QTest.keyClick(box.search, Qt.Key.Key_Escape)
    assert not box.popup.isVisible()
    box.pills._pills["B"].click()
    assert box.selectedItems() == ["Green"]
    assert len(events) == 5
    box.selectAll()
    box.clear()
    assert box.count() == 0 and not box.selectedItems()
    box.close()


def test_closed_multi_select_releases_pending_pill_layout(qapp):
    box = MultiSelectComboBox(items=["One", "Two"])
    box.show()
    box.selectAll()
    qapp.processEvents()
    box.clearSelection()
    box.close()

    # A pending layout request must not outlive the last reference to the box.
    owner = weakref.ref(box)
    del box
    assert owner() is None
    qapp.processEvents()


def test_multi_select_click_indicator_and_label_once_each(qapp):
    box = MultiSelectComboBox(items=["One", "Two"])
    box.show()
    box.showPopup()
    qapp.processEvents()
    view = box.list_widget
    first = view.visualItemRect(view.item(0))
    events = QSignalSpy(box.selectionChanged)
    for x in (9, first.center().x()):
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(x, first.center().y()))
    assert list(events) == [[["One"]], [[]]]
    box.hidePopup()
    box.close()


def test_new_controls_round_trip_in_dynamic_rows():
    rows = DynamicRowListWidget(lambda: [
        FileLineEdit(mode="save"), FloatSlider(), RangeSlider(),
        MultiSelectComboBox(items=["A", "B", "C"]),
    ])
    original = ["data.csv", 0.25, (12, 72), ["B", "C"]]
    rows.from_list([original])
    rows.duplicate(rows.item(0))
    assert rows.to_list() == [original, original]
    with pytest.raises(ValueError):
        rows.from_list([["new.csv", 0.5, (20, 80), ["D"]]])
    assert rows.to_list() == [original, original]


@pytest.mark.parametrize("font_scope", ["default", "application", "widget"])
def test_native_density_matches_unstyled_qt(qapp, font_scope):
    old_palette, old_sheet, old_font = qapp.palette(), qapp.styleSheet(), qapp.font()
    panel = QtWidgets.QWidget()
    try:
        qapp.setStyleSheet("")
        font = qapp.font()
        font.setPointSize(18)
        if font_scope == "application":
            qapp.setFont(font)
        layout = QtWidgets.QVBoxLayout(panel)
        line, combo = QtWidgets.QLineEdit(), QtWidgets.QComboBox()
        button, spin = QtWidgets.QPushButton("Test"), QtWidgets.QDoubleSpinBox()
        standard = [line, combo, button, spin, QtWidgets.QCheckBox("Test")]
        fields = [FileLineEdit(), DirectoryLineEdit(), RegexLineEdit(), StringFilterLineEdit()]
        multi, pill, slider = MultiSelectComboBox(), PillButton("Test"), FloatSlider()
        for widget in [*standard, *fields, multi, pill, slider]:
            if font_scope == "widget":
                widget.setFont(font)
            layout.addWidget(widget)
        panel.show()
        qapp.processEvents()
        baseline = [w.sizeHint() for w in standard]
        spacing = layout.spacing()

        for theme, previous in [("light", "comfortable"), ("dark", "compact")]:
            apply_theme(qapp, theme=theme, density=previous)
            qapp.processEvents()
            previous_heights = [field.sizeHint().height() for field in fields]
            apply_theme(qapp, theme=theme, density="native", error="#bb0044")
            qapp.processEvents()
            assert [w.sizeHint() for w in standard] == baseline
            assert layout.spacing() == spacing
            assert all(field.height() == line.height() for field in fields)
            assert multi.button.height() == combo.height()
            assert pill.height() == button.height()
            assert slider.height() == spin.height()

            fields[0].setText("missing-file.invalid")
            qapp.processEvents()
            warning = fields[0].findChild(QtWidgets.QPushButton, "kitInputError")
            assert warning.isVisible() and warning.palette().buttonText().color().name() == "#bb0044"
            assert fields[0].height() == line.height()
            fields[0].setText("")
            apply_theme(qapp, theme=theme, density=previous)
            qapp.processEvents()
            assert [field.sizeHint().height() for field in fields] == previous_heights
    finally:
        panel.close()
        restore_theme(qapp)
        qapp.setFont(old_font)
        qapp.setPalette(old_palette)
        qapp.setStyleSheet(old_sheet)


def test_gallery_pages_and_theme_switch(qapp):
    from pyqt_widget_kit.gallery import WidgetGallery

    old_palette = qapp.palette()
    old_sheet = qapp.styleSheet()
    gallery = WidgetGallery()
    try:
        gallery.show()
        qapp.processEvents()
        switch = gallery.findChild(OnOffButton, "actionToggle")
        code = gallery.findChild(QtWidgets.QLabel, "toggleCode")
        automatic = switch.sizeHint()
        assert gallery.toggle_sizes.checkedId() == 0
        for height in range(16, 33, 2):
            sample = gallery.toggle_sizes.button(height)
            sample.click()
            assert gallery.toggle_sizes.checkedButton() is sample
            assert sample.sizeHint().height() == height
            assert switch.sizeHint().width() - sample.sizeHint().width() == (
                automatic.width() - gallery.toggle_sizes.button(0).sizeHint().width()
            )
            assert code.text() == f"OnOffButton(button_size={height})"
        gallery.toggle_sizes.button(0).click()
        assert switch.sizeHint() == automatic and code.text() == "OnOffButton()"
        action = gallery.findChild(DeleteButton, "sampleDeleteButton")
        settings = gallery.findChild(LineEditListWidget, "excludedFiles")
        assert switch.isChecked() and action.isEnabled()
        switch.click()
        assert not action.isEnabled()
        assert settings.isEnabled() and settings.to_list()[0] == "**/.svn"
        switch.click()
        assert action.isEnabled()
        old = gallery.channels.palette().highlight().color()
        gallery.theme.setCurrentIndex(1)
        gallery.density.setCurrentIndex(1)
        gallery.accent.setCurrentIndex(2)
        qapp.processEvents()
        palette = gallery.channels.palette()
        assert palette.highlight().color() != old
        assert palette.base().color().lightness() < palette.text().color().lightness()
        for index in range(gallery.pages.count()):
            gallery.navigation.button(index).click()
            qapp.processEvents()
            assert gallery.pages.currentIndex() == index
            assert not gallery.grab().isNull()
            if gallery.comparison.isVisible():
                assert gallery.comparison.file.lineEdit().hasFocus()
                assert gallery.comparison.conditions.isInvalid()
                for tab in range(gallery.comparison.count()):
                    gallery.comparison.setCurrentIndex(tab)
                    qapp.processEvents()
                    assert not gallery.comparison.grab().isNull()
                view = gallery.comparison.findChild(QtWidgets.QTableWidget)
                assert view.palette().text().color() == qapp.palette().text().color()
        assert gallery.channels.selectedItems() == ["Temperature", "Pressure"]
        gallery.density.setCurrentText("Native")
        qapp.processEvents()
        assert gallery.density.currentText() == "Native"
        assert gallery.toggle_sizes.button(0).sizeHint() == QtCore.QSize(36, 16)
        assert gallery.status.palette().windowText().color() == qapp.palette().windowText().color()
        assert gallery.channels.button.sizeHint().height() == gallery.density.sizeHint().height()
        assert FileLineEdit().sizeHint().height() == QtWidgets.QLineEdit().sizeHint().height()
        gallery.integration.setCurrentText("Host defaults")
        assert qapp.styleSheet() == old_sheet and qapp.palette() == old_palette
        assert not gallery.theme.isEnabled()
        gallery.integration.setCurrentText("Kit only")
        assert "PillButton" in qapp.styleSheet() and "QScrollBar::handle" not in qapp.styleSheet()
        gallery.integration.setCurrentText("Application theme")
        gallery.theme.setCurrentText("System")
        assert gallery.theme.isEnabled()
        apply_theme(qapp, accent="#6108fa")
        assert qapp.palette().highlight().color().name() == "#6108fa"
        with pytest.raises(ValueError):
            apply_theme(qapp, theme="unknown")
        with pytest.raises(ValueError, match="density"):
            apply_theme(qapp, density="unknown")
    finally:
        gallery.close()
        gallery.deleteLater()
        # The offscreen tests have no event loop to dispose of the gallery before the next theme change.
        qapp.sendPostedEvents(gallery, QtCore.QEvent.Type.DeferredDelete)
        qapp.setPalette(old_palette)
        qapp.setStyleSheet(old_sheet)
