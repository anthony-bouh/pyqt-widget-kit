"""Star rating behavior, including the distinction between preview and selection."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit import DynamicRowListWidget, StarRatingWidget, apply_theme, restore_theme, controls


@pytest.fixture(scope="module", autouse=True)
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def rating(app):
    widget = StarRatingWidget(value=3)
    widget.show()
    app.processEvents()
    yield widget
    widget.close()
    restore_theme(app)


def center(widget, column):
    x = int((column - 0.5) * widget.width() / widget.maximum())
    return QtCore.QPoint(x, widget.height() // 2)


def test_default_and_custom_star_counts():
    assert controls.StarRatingWidget is StarRatingWidget
    default = StarRatingWidget()
    assert (default.minimum(), default.maximum(), default.value()) == (0, 5, 0)
    parent = QtWidgets.QWidget()
    custom = StarRatingWidget(parent, max_stars=10, value=7)
    assert custom.parent() is parent
    assert (custom.maximum(), custom.value()) == (10, 7)
    assert custom.sizeHint().width() == 2 * default.sizeHint().width()
    changed = QSignalSpy(custom.valueChanged)
    custom.setValue(7)
    custom.setValue(11)
    custom.clear()
    custom.clear()
    assert [args[0] for args in changed] == [10, 0]


@pytest.mark.parametrize("count", [0, -1, 2.5, True])
def test_invalid_star_counts(count):
    with pytest.raises(ValueError, match="max_stars"):
        StarRatingWidget(max_stars=count)


def test_mouse_preview_and_drag_commit_one_value(app, rating):
    changed = QSignalSpy(rating.valueChanged)
    app.sendEvent(rating, QtCore.QEvent(QtCore.QEvent.Type.Leave))
    initial = rating.grab().toImage()
    QTest.mouseMove(rating, center(rating, 1))
    QTest.mouseMove(rating, center(rating, 4))
    assert rating.grab().toImage() != initial
    app.sendEvent(rating, QtCore.QEvent(QtCore.QEvent.Type.Leave))
    assert rating.grab().toImage() == initial
    QTest.mousePress(rating, Qt.MouseButton.LeftButton, pos=center(rating, 1))
    QTest.mouseMove(rating, center(rating, 5))
    assert rating.value() == 3 and rating.sliderPosition() == 5 and not changed
    QTest.mouseRelease(rating, Qt.MouseButton.LeftButton, pos=center(rating, 5))
    assert rating.value() == 5 and len(changed) == 1
    QTest.mouseClick(rating, Qt.MouseButton.LeftButton, pos=center(rating, 2))
    assert rating.value() == 2 and len(changed) == 2
    QTest.mousePress(rating, Qt.MouseButton.LeftButton, pos=center(rating, 3))
    QTest.mouseRelease(rating, Qt.MouseButton.LeftButton, pos=QtCore.QPoint(-2, 4))
    assert rating.value() == 2 and len(changed) == 2


def test_keyboard_rtl_and_disabled(rating):
    rating.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    QTest.mouseClick(rating, Qt.MouseButton.LeftButton, pos=center(rating, 5))
    assert rating.value() == 1
    QTest.keyClick(rating, Qt.Key.Key_Left)
    assert rating.value() == 2
    QTest.keyClick(rating, Qt.Key.Key_End)
    assert rating.value() == 5
    QTest.keyClick(rating, Qt.Key.Key_Home)
    assert rating.value() == 0
    QTest.mouseClick(rating, Qt.MouseButton.LeftButton, pos=center(rating, 1))
    assert rating.value() == 5
    QTest.keyClick(rating, Qt.Key.Key_Delete)
    assert rating.value() == 0
    rating.setEnabled(False)
    QTest.mouseClick(rating, Qt.MouseButton.LeftButton, pos=center(rating, 1))
    assert rating.value() == 0


def test_rating_respects_palette_scaling_and_signal_blocking(app, rating):
    changed = QSignalSpy(rating.valueChanged)
    for mode, density in (("dark", "compact"), ("light", "comfortable"), ("dark", "native")):
        apply_theme(app, mode, density=density)
        rating.adjustSize()
        app.processEvents()
        with QtCore.QSignalBlocker(rating):
            rating.clear()
            rating.setValue(3)
        image = rating.grab().toImage()
        scale = image.devicePixelRatio()
        accent = rating.palette().highlight().color()
        assert image.pixelColor(center(rating, 1) * scale) == accent
        assert image.pixelColor(center(rating, 4) * scale) != accent
    assert not changed


@pytest.mark.parametrize("lazy", [False, True])
def test_dynamic_rows_preserve_rating_and_reject_invalid_imports(lazy):
    rows = DynamicRowListWidget(lambda: [StarRatingWidget(max_stars=7)], lazy=lazy)
    rows.from_list([[6], [0]])
    rows.duplicate(rows.item(0))
    assert rows.to_list() == [[6], [6], [0]]
    for value in (8, -1, 1.5):
        with pytest.raises(ValueError):
            rows.from_list([[1], [value]])
        assert rows.to_list() == [[6], [6], [0]]
