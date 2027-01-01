"""The public icon factories and the gallery use exactly the packaged SVGs."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtTest import QTest

import pyqt_widget_kit as kit
from pyqt_widget_kit import icons


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_catalog_is_complete_and_renders_every_svg(app):
    root = Path(kit.__file__).parent / "svg"
    expected = {p.stem.replace("-", "_") for p in root.glob("*.svg")}
    for variant, suffix in (("color", ""), ("black", "_mono")):
        expected.update(p.stem.replace("-", "_") + suffix for p in (root / "file-icons" / variant).glob("*.svg"))
    assert "icons" in kit.__all__ and kit.icons is icons
    assert icons.names() == tuple(sorted(expected))
    for name in icons.names():
        icon = getattr(icons, name)()
        assert isinstance(icon, QtGui.QIcon) and not icon.isNull()
        assert icon.cacheKey() == icons.get(name).cacheKey()
        image = icon.pixmap(32, 32).toImage()
        assert not image.isNull(), name
        assert any(image.pixelColor(x, y).alpha() for x in range(image.width()) for y in range(image.height())), name


def test_factories_read_artwork_only_when_drawn(app):
    with patch.object(icons, "_bundled_icon", wraps=icons._bundled_icon) as load:
        assert "folder_open" in icons.names()
        icon = icons.folder_open(color="#28617d")
        load.assert_not_called()
        assert not icon.pixmap(32, 32).isNull()
        load.assert_called_once()


def test_icons_follow_application_palette_in_existing_qt_controls(app):
    kit.apply_theme(app, theme="light")
    try:
        button = QtWidgets.QPushButton()
        button.setIcon(icons.folder())
        action = QtGui.QAction(icons.edit(), "Edit", button)
        window = QtWidgets.QWidget()
        window.setWindowIcon(icons.analytics())
        fixed = icons.trash(color="#E74C3C")
        assert fixed.cacheKey() == icons.get("trash", color=QtGui.QColor("#e74c3c")).cacheKey()
        colored, mono = icons.file_csv(), icons.file_csv_mono()
        sources = (button.icon(), action.icon(), window.windowIcon(), colored, mono, fixed)
        light = [icon.pixmap(24, 24).toImage() for icon in sources]
        assert light[3] != light[4]
        kit.apply_theme(app, theme="dark")
        dark = [icon.pixmap(24, 24).toImage() for icon in sources]
        assert all(a != b for a, b in zip(light[:-1], dark[:-1]))
        assert light[-1] == dark[-1]
        assert any(dark[-1].pixelColor(x, y) == QtGui.QColor("#e74c3c") for x in range(24) for y in range(24))
        assert button.icon().pixmap(24, 24, QtGui.QIcon.Mode.Disabled).toImage() != dark[0]
    finally:
        kit.restore_theme(app)


@pytest.mark.parametrize("scale", [1.0, 1.5, 2.0])
def test_size_is_an_optional_logical_limit(app, scale):
    size = QtCore.QSize(24, 24)
    large = QtCore.QSize(48, 48)
    icon = icons.settings(size=24)
    assert icon.availableSizes() == [size]
    assert icon.actualSize(large) == size
    assert icon.actualSize(QtCore.QSize(12, 16)) == QtCore.QSize(12, 12)
    assert icons.settings().actualSize(large) == large
    pixmap = icon.pixmap(size, scale)
    assert pixmap.size() == size * scale and pixmap.devicePixelRatio() == scale
    assert pixmap.toImage().pixelColor(0, 0).alpha() == 0


def test_icon_lookup_rejects_bad_options():
    with pytest.raises(ValueError, match="Unknown icon"):
        icons.get("../folder")
    with pytest.raises(ValueError, match="color"):
        icons.folder(color="no-such-color")
    for size in (0, -4, 1.5, True):
        with pytest.raises(ValueError, match="size"):
            icons.folder(size=size)


def test_gallery_filters_previews_and_copies_runnable_code(app):
    from pyqt_widget_kit.gallery import WidgetGallery

    gallery = WidgetGallery()
    try:
        gallery.show()
        next(button for button in gallery.navigation.buttons() if button.text() == "Icons").click()
        app.processEvents()
        panel = gallery.icon_browser
        assert panel.grid.count() == len(icons.names())
        panel.search.setText("ai-assistant.svg")
        assert panel.grid.currentItem().text() == "AI assistant"
        assert "icons.ai_assistant(" in panel.code.text()
        panel.search.setText("USD circle")
        assert panel.grid.currentItem().text() == "USD circle"
        assert "icons.usd_circle(" in panel.code.text()
        panel.search.setText("small arrow")
        assert panel.grid.count() == 4
        panel.grid.setCurrentRow(1)
        QTest.keyClick(panel.grid, QtCore.Qt.Key.Key_Right)
        assert panel.grid.currentRow() == 2
        panel.search.setText("icons.file_csv()")
        assert panel.grid.count() == 2
        panel.category.setCurrentText("Monochrome files")
        assert panel.grid.count() == 1 and "icons.file_csv_mono(" in panel.code.text()
        panel.edge.setValue(48)
        with patch.object(QtWidgets.QColorDialog, "getColor", return_value=QtGui.QColor("#438ace")):
            panel.color.click()
        assert panel.grid.iconSize() == QtCore.QSize(48, 48)
        assert panel.grid.tint == "#438ace"
        with patch.object(QtWidgets.QApplication, "clipboard") as clipboard:
            panel.copy.click()
            clipboard.return_value.setText.assert_called_once_with(
                'from pyqt_widget_kit import icons\nicon = icons.file_csv_mono(color="#438ace", size=48)'
            )
        panel.reset.click()
        assert panel.grid.tint is None and panel.edge.value() == 32
        panel.search.setText("missing icon")
        assert not panel.grid.count() and not panel.copy.isEnabled() and not panel.code.text()
        panel.search.clear()
        panel.category.setCurrentText("Interface")
        assert panel.grid.count() == len([name for name in icons.names() if not name.startswith("file_")])
        assert panel.copy.isEnabled()
    finally:
        gallery.close()
        gallery.deleteLater()
        app.sendPostedEvents(gallery, QtCore.QEvent.Type.DeferredDelete)
