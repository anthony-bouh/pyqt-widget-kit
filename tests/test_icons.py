from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets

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
