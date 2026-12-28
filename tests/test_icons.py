from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtTest import QSignalSpy, QTest

import pyqt_widget_kit as kit
from pyqt_widget_kit import controls
from pyqt_widget_kit import (
    BaseFigureWidget,
    DynamicRowListWidget,
    EditableStringListWidget,
    IconButton,
    RightLeftButton,
    UpDownButton,
    resource_path,
)


@pytest.fixture(scope="module", autouse=True)
def qapp() -> QtWidgets.QApplication:
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _image(button: IconButton, scale: float = 2.0) -> QtGui.QImage:
    return button.icon().pixmap(QtCore.QSize(14, 14), scale).toImage()


def test_missing_svg_uses_dummy_until_artwork_is_added(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    target = Path("svg/new-action.svg")
    dummy = _image(IconButton("svg/dummy.svg"))
    assert not dummy.isNull()
    assert _image(IconButton(target.as_posix())) == dummy

    target.parent.mkdir()
    target.write_bytes(Path(resource_path("svg/folder.svg")).read_bytes())
    assert _image(IconButton(target.as_posix())) == _image(IconButton("svg/folder.svg")) != dummy


def test_list_and_chart_buttons_render_without_placeholders() -> None:
    strings = EditableStringListWidget()
    strings.addRow("Example")
    rows = DynamicRowListWidget(lambda: [QtWidgets.QLineEdit()])
    rows.addRow()
    chart = BaseFigureWidget()
    dummy = IconButton("svg/dummy.svg")
    for widget in (strings, rows, chart.hover_toolbar):
        buttons = widget.findChildren(IconButton)
        assert buttons
        for button in buttons:
            size = button.iconSize()
            if button.text():
                assert button.sizeHint().width() > size.width() + button.fontMetrics().horizontalAdvance(button.text())
            else:
                assert button.width() == button.height()
                assert 0 < size.width() == size.height() <= button.width() - 6
            image = button.icon().pixmap(size).toImage()
            assert not image.isNull(), button.toolTip()
            assert image != dummy.icon().pixmap(size).toImage(), button.toolTip()
    chart.close()


@pytest.mark.parametrize("scale", [1.0, 1.5, 2.0])
def test_svg_respects_scale_transparency_and_button_palette(scale: float) -> None:
    button = IconButton("svg/check.svg")
    for color in ("#132333", "#f0f3f5"):
        palette = button.palette()
        palette.setColor(QtGui.QPalette.ColorRole.ButtonText, QtGui.QColor(color))
        button.setPalette(palette)
        image = _image(button, scale)
        assert image.size() == QtCore.QSize(14, 14) * scale
        assert image.devicePixelRatio() == scale
        assert image.pixelColor(0, 0).alpha() == 0
        assert any(
            image.pixelColor(x, y) == QtGui.QColor(color)
            for x in range(image.width()) for y in range(image.height())
        )


@pytest.mark.parametrize("widget,initial,toggled", [(UpDownButton, "up", "down"), (RightLeftButton, "right", "left")])
def test_direction_buttons_switch_svg_with_state(widget, initial: str, toggled: str) -> None:
    parent = QtWidgets.QWidget()
    button = widget(parent)
    assert button.parent() is parent
    states = []
    button.switch.connect(states.append)
    for direction in (initial, toggled, initial):
        assert _image(button) == _image(IconButton(f"svg/arrow-small-{direction}.svg"))
        assert button.toolTip().lower() == direction
        button.click()
    assert states == [True, False, True]


@pytest.mark.parametrize("preset, label, svg", [
    (kit.AddButton, "Add", "plus-small"),
    (kit.RemoveButton, "Remove", "minus-small"),
    (kit.DeleteButton, "Delete", "trash"),
    (kit.DuplicateButton, "Duplicate", "duplicate"),
    (kit.ClearButton, "Clear", "cross-small"),
    (kit.BrowseButton, "Browse", "folder-open"),
    (kit.ConfirmButton, "Confirm", "check"),
])
def test_action_presets_use_bundled_artwork_and_qt_signals(preset, label, svg):
    assert preset.__name__ in kit.__all__ and preset.__name__ in controls.__all__
    assert getattr(controls, preset.__name__) is preset
    parent = QtWidgets.QWidget()
    button = preset(parent)
    assert isinstance(button, IconButton) and button.parent() is parent
    assert button.toolTip() == button.accessibleName() == label
    assert not button.text() and button.width() == button.height()
    assert button.iconSize().width() <= button.width() - 6
    expected = IconButton(f"svg/{svg}.svg")
    assert _image(button) == _image(expected) != _image(IconButton("svg/dummy.svg"))
    assert not _image(button).isNull()
    clicks = QSignalSpy(button.clicked)
    QTest.keyClick(button, QtCore.Qt.Key.Key_Space)
    assert len(clicks) == 1
    button.setEnabled(False)
    button.click()
    assert len(clicks) == 1


def test_action_customizations_and_accessible_labels():
    custom = kit.BrowseButton(tooltip="Choose a folder", icon="svg/folder.svg", button_size=26, icon_size=15)
    assert custom.toolTip() == custom.accessibleName() == "Choose a folder"
    assert custom.size() == QtCore.QSize(26, 26) and custom.iconSize() == QtCore.QSize(15, 15)
    assert _image(custom) == _image(IconButton("svg/folder.svg"))
    custom.setText("Browse folders")
    assert custom.accessibleName() == "Browse folders" and custom.toolTip() == "Choose a folder"
    custom.setText("")
    assert custom.size() == QtCore.QSize(26, 26)
    assert custom.accessibleName() == "Choose a folder"
    icon = QtGui.QIcon(resource_path("svg/file-icons/color/file-csv.svg"))
    button = kit.AddButton("Import", icon=icon)
    assert button.text() == button.accessibleName() == button.toolTip() == "Import"
    assert button.icon().cacheKey() == icon.cacheKey()
    button.setText("Import data")
    assert button.toolTip() == button.accessibleName() == "Import data"


def test_database_file_icons_follow_the_extension_and_keep_version_labels():
    field = kit.FileLineEdit(validation="external")
    extensions = ("sqlite", "sqlite2", "sqlite3", "sqlitedb", "db", "db2", "db3", "s2db", "s3db", "sl2", "sl3", "sql")
    for extension in extensions:
        field.setText(f"backup.2026.{extension.upper()}")
        assert field._icon_name == f"svg/file-icons/color/file-{extension}.svg"
        assert not field._icon.pixmap().isNull()
    field.setText("backup.sqlite4")
    assert field._icon_name.endswith("/file-unknown.svg")

    for variant in ("black", "color"):
        images = {}
        for extension in (*extensions, "unknown"):
            path = resource_path(f"svg/file-icons/{variant}/file-{extension}.svg")
            images[extension] = QtGui.QIcon(path).pixmap(64).toImage()
            assert not images[extension].isNull(), path
        assert all(images[ext] != images["unknown"] for ext in extensions)
        assert images["sqlite"] != images["sqlite2"]
        assert images["sqlite"] != images["sqlite3"]
        assert images["sqlite2"] != images["sqlite3"]


def test_reusable_actions_in_lists_inputs_and_charts():
    rows = EditableStringListWidget()
    rows.addRow("Keep")
    row = rows.itemWidget(rows.item(0))
    assert isinstance(row.remove_button, kit.RemoveButton)
    assert row.remove_button.toolTip() == "Remove row"
    assert isinstance(row.duplicate_button, kit.DuplicateButton)
    assert rows.findChild(kit.AddButton).text() == "Add row"
    for field in (kit.DirectoryLineEdit(), kit.FileLineEdit()):
        assert isinstance(field._browse_button, kit.BrowseButton)
        assert isinstance(field._clear_button, kit.ClearButton)
    choices = kit.MultiSelectComboBox()
    assert isinstance(choices._clear, kit.ClearButton)
    assert choices.popup.findChild(kit.ConfirmButton).text() == "Done"
    chart = BaseFigureWidget()
    assert isinstance(chart.toolbar_buttons["add_region"], kit.AddButton)
    assert isinstance(chart.toolbar_buttons["clear_curves"], kit.ClearButton)
    chart.close()


def test_on_off_button_tracks_clicks_and_silent_restores(qapp):
    assert controls.OnOffButton is kit.OnOffButton
    button = kit.OnOffButton()
    assert button.isCheckable() and not button.isChecked()
    assert button.sizeHint().width() > button.sizeHint().height()
    states = []
    button.switch.connect(states.append)
    toggled = QSignalSpy(button.toggled)
    off = _image(IconButton("svg/toggle-off.svg"))
    on = _image(IconButton("svg/toggle-on.svg"))
    assert off != on and _image(IconButton("svg/dummy.svg")) not in (off, on)

    def verify(checked):
        assert button.isChecked() is checked
        assert button.toolTip() == button.accessibleName() == ("On" if checked else "Off")
        assert _image(button) == (on if checked else off)

    button.show()
    try:
        qapp.processEvents()
        verify(False)
        QTest.mouseClick(button, QtCore.Qt.MouseButton.LeftButton)
        verify(True)
        QTest.keyClick(button, QtCore.Qt.Key.Key_Space)
        verify(False)
        button.setChecked(True)
        button.setChecked(True)
        verify(True)
        with QtCore.QSignalBlocker(button):
            button.setChecked(False)
            verify(False)
            QTest.mouseClick(button, QtCore.Qt.MouseButton.LeftButton)
            verify(True)
        button.setDisabled(True)
        button.click()
        verify(True)
        assert states == [True, False, True]
        assert [args[0] for args in toggled] == states
    finally:
        button.close()


def test_on_off_button_retains_custom_labels_and_initial_state():
    parent = QtWidgets.QWidget()
    button = kit.OnOffButton(parent, checked=True, text="Live updates", tooltip="Refresh automatically")
    assert button.parent() is parent and button.isChecked()
    assert _image(button) == _image(IconButton("svg/toggle-on.svg"))
    button.toggle()
    assert not button.isChecked()
    assert button.accessibleName() == button.text() == "Live updates"
    assert button.toolTip() == "Refresh automatically"
    button.setText("")
    button.click()
    assert button.toolTip() == button.accessibleName() == "Refresh automatically"


def test_switch_sizes_with_its_label_and_preserves_explicit_icon_buttons():
    button = kit.OnOffButton(button_size=30)
    plain = button.sizeHint()
    assert plain.height() == 30 and plain.width() > plain.height()
    button.setText("Live updates")
    assert button.sizeHint().width() >= plain.width() + button.fontMetrics().horizontalAdvance(button.text())
    button.setText("")
    assert button.sizeHint() == plain

    custom = kit.OnOffButton(icon="svg/check.svg", button_size=24)
    assert custom.size() == QtCore.QSize(24, 24)
    custom.click()
    assert custom.isChecked() and _image(custom) == _image(IconButton("svg/check.svg"))
