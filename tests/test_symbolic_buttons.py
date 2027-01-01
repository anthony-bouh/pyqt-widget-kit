"""Public icon-source and flat toolbar integration, including scaled Qt rendering."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import IconButton, IconMenuButton, apply_theme, restore_theme


@pytest.fixture
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    restore_theme(app)
    yield app
    app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    restore_theme(app)


@pytest.fixture
def artwork(tmp_path):
    paths = []
    for name, offset in (("left", 0), ("right", 8)):
        path = tmp_path / f"{name}.svg"
        path.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
            f'<rect x="{offset}" width="8" height="8" fill="#ff0000"/>'
            f'<rect x="{offset}" y="8" width="8" height="8" fill="#0000ff"/></svg>',
            encoding="utf-8",
        )
        paths.append(path)
    return paths


def _render(button, scale):
    pixmap = QtGui.QPixmap(button.size() * scale)
    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    button.render(pixmap)
    return pixmap.toImage()


@pytest.mark.parametrize("variant", ["default", "flat"])
def test_icon_menu_button_centers_dots_without_an_extra_arrow(app, variant):
    menu = QtWidgets.QMenu()
    menu.addAction("Copy")
    button = IconMenuButton(menu, tooltip="More actions", variant=variant)
    dots = IconButton("svg/dots.svg", variant=variant)
    for density in ("native", "dense", "compact", "comfortable"):
        apply_theme(app, theme="dark", density=density)
        for scale in (1.0, 1.5):
            assert _render(button, scale) == _render(dots, scale)

    assert button.menu() is menu
    button.setText("More")
    option = QtWidgets.QStyleOptionButton()
    button.initStyleOption(option)
    assert option.features & QtWidgets.QStyleOptionButton.ButtonFeature.HasMenu


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_custom_icons_retain_colors_or_follow_live_theme_and_source(app, artwork, scale):
    host = QtWidgets.QWidget()
    row = QtWidgets.QHBoxLayout(host)
    flat = IconButton(artwork[0], tooltip="Expand", symbolic=True, variant="flat")
    original = IconButton(artwork[0])
    for button in (flat, original):
        row.addWidget(button)
    host.show()
    try:
        for theme in ("light", "dark"):
            apply_theme(app, theme=theme, density="native")
            app.processEvents()
            assert flat.isFlat() and not original.isFlat()
            assert flat.size() == original.size() == QtCore.QSize(22, 22)
            size = flat.iconSize()
            assert size == original.iconSize()
            colors = original.icon().pixmap(size, scale).toImage()
            assert colors.pixelColor(colors.width() // 4, colors.height() // 4).name() == "#ff0000"
            assert colors.pixelColor(colors.width() // 4, colors.height() * 3 // 4).name() == "#0000ff"
            original_button = _render(original, scale)

            first, second = artwork if theme == "light" else reversed(artwork)
            before = _render(flat, scale)
            assert before.size() == flat.size() * scale
            icon = flat.icon().pixmap(size, scale)
            assert icon.size() == size * scale and icon.devicePixelRatio() == scale
            x = icon.width() // 4 if first == artwork[0] else icon.width() * 3 // 4
            y = icon.height() // 2
            assert icon.toImage().pixelColor(x, y) == flat.palette().buttonText().color()

            flat.setIconSource(second)
            app.processEvents()
            after = flat.icon().pixmap(size, scale).toImage()
            assert after.pixelColor(x, y).alpha() == 0
            assert after.pixelColor(after.width() - 1 - x, y) == flat.palette().buttonText().color()
            assert before != _render(flat, scale)
            assert original_button == _render(original, scale)
            assert flat.size() == original.size() and flat.iconSize() == size
            assert flat.accessibleName() == "Expand"

        icon = QtGui.QIcon(str(artwork[0]))
        flat.setIconSource(icon, symbolic=False)
        assert flat.icon().cacheKey() == icon.cacheKey()
        flat.setIconSource(icon, symbolic=True)
        assert flat.icon().pixmap(16, 16).toImage().pixelColor(4, 4) == flat.palette().buttonText().color()
    finally:
        host.close()
        host.deleteLater()


@pytest.mark.parametrize("density", ["native", "compact", "comfortable"])
def test_flat_button_feedback_and_keyboard_activation(app, artwork, density):
    host = QtWidgets.QWidget()
    layout = QtWidgets.QHBoxLayout(host)
    first = QtWidgets.QPushButton("First")
    button = IconButton(artwork[0], tooltip="Toggle", variant="flat", symbolic=True)
    button.setCheckable(True)
    layout.addWidget(first)
    layout.addWidget(button)
    clicks = QSignalSpy(button.clicked)

    def colors():
        app.processEvents()
        image = button.grab().toImage()
        y = image.height() // 2
        # The edge has no contrasting stroke in any state.
        assert image.pixelColor(0, y) == image.pixelColor(1, y)
        return image.pixelColor(0, y), image.pixelColor(image.width() // 3, image.height() // 3)

    host.show()
    try:
        for theme in ("light", "dark"):
            apply_theme(app, theme=theme, density=density)
            app.processEvents()
            first.setFocus()
            app.sendEvent(button, QtCore.QEvent(QtCore.QEvent.Type.Leave))
            button.setEnabled(True)
            button.setChecked(False)
            palette = app.palette()
            idle = colors()
            assert idle == (palette.window().color(), palette.buttonText().color())
            # Send enter/leave explicitly. Offscreen cursor positioning can miss at fractional DPR.
            point = QtCore.QPointF(button.rect().center())
            app.sendEvent(button, QtGui.QEnterEvent(point, button.mapTo(host, point), button.mapToGlobal(point)))
            assert colors() != idle
            app.sendEvent(button, QtCore.QEvent(QtCore.QEvent.Type.Leave))
            QTest.keyClick(first, Qt.Key.Key_Tab)
            assert button.hasFocus()
            focused = colors()
            assert focused != idle
            QTest.keyPress(button, Qt.Key.Key_Space)
            assert colors() != focused
            QTest.keyRelease(button, Qt.Key.Key_Space)
            assert colors() == (palette.highlight().color(), palette.highlightedText().color())
            button.setDisabled(True)
            disabled = palette.color(QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.ButtonText)
            assert colors()[1] == disabled
        assert len(clicks) == 2
    finally:
        host.close()
        host.deleteLater()


def test_unknown_variant_fails_clearly(app):
    with pytest.raises(ValueError, match="variant"):
        IconButton("svg/check.svg", variant="floating")
