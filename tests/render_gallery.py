"""Regenerate the Qt comparison references with an editable installation."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_FONT_DPI"] = "96"
os.environ["QT_SCALE_FACTOR"] = "1"

from PyQt6 import QtCore, QtGui, QtWidgets

from pyqt_widget_kit import FileLineEdit, MultiSelectComboBox, OnOffButton, PillSelector, RegexLineEdit, apply_theme
from pyqt_widget_kit.gallery import WidgetGallery


def reference_app(*, require_font: bool = True) -> QtWidgets.QApplication:
    QtCore.QLocale.setDefault(QtCore.QLocale.c())
    app = QtWidgets.QApplication([])
    app.setStyle("Fusion")
    # Offscreen Qt on Windows may start without the system fonts registered.
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name in ("segoeui", "segoeuib", "seguisb", "segoeuii"):
        path = fonts / f"{name}.ttf"
        if path.exists():
            QtGui.QFontDatabase.addApplicationFont(str(path))
    if "Segoe UI" in QtGui.QFontDatabase.families():
        app.setFont(QtGui.QFont("Segoe UI", 9))
    elif require_font:
        raise RuntimeError("The reference images require Segoe UI at 9 pt.")
    app.setCursorFlashTime(0)
    return app


def capture(widget: QtWidgets.QWidget, path: Path, check: bool) -> None:
    pixmap = widget.grab()
    if check:
        reference = QtGui.QImage(str(path))
        format_ = QtGui.QImage.Format.Format_RGB32
        if reference.isNull() or reference.convertToFormat(format_) != pixmap.toImage().convertToFormat(format_):
            raise AssertionError(f"Gallery reference differs at {path}")
    elif not pixmap.save(str(path)):
        raise OSError(f"Could not save {path}")
    print(path)


def input_checks(app: QtWidgets.QApplication, path: Path, density: str, check: bool) -> None:
    apply_theme(app, "dark", density=density)
    panel = QtWidgets.QWidget()
    form = QtWidgets.QVBoxLayout(panel)
    form.setContentsMargins(18, 18, 18, 18)
    form.setSpacing(10)
    narrow = QtWidgets.QHBoxLayout()
    narrow.addWidget(QtWidgets.QLabel("Invalid pattern"))
    narrow.addStretch()
    field = RegexLineEdit(multi_regex_enabled=True)
    field.setFixedWidth(140)
    narrow.addWidget(field)
    form.addLayout(narrow)
    files = [FileLineEdit(text=filename, mode="save") for filename in ("readings.csv", "notes.txt")]
    for edit in files:
        form.addWidget(edit)
    multi = MultiSelectComboBox(items=[f"Sensor {i:02d}" for i in range(1, 51)])
    multi.selectAll()
    form.addWidget(multi)
    form.addWidget(QtWidgets.QLabel("Right-to-left layout"))
    rtl = PillSelector()
    rtl.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
    rtl.setContentsMargins(0, 0, 0, 0)
    rtl.set_pills(["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh"])
    rtl.set_selected_pills(["First", "Fifth"])
    form.addWidget(rtl)
    panel.setFixedWidth(356)
    panel.show()
    field.setFocus()
    field.setText("probe[")
    for _ in range(5):
        app.processEvents()
    panel.resize(panel.width(), form.totalHeightForWidth(panel.width()))
    for _ in range(5):
        app.processEvents()
    assert field._error.isVisible() and field._overflow.isVisible()
    assert 0 <= field.lineEdit().cursorRect().x() < field._error.x()
    assert all(not edit._icon.pixmap().isNull() for edit in files)
    more = multi.pills.findChild(QtWidgets.QPushButton, "morePills")
    assert more.isVisible() and more.geometry().bottom() < multi.pills.height()
    assert rtl._pills["First"].geometry().right() == rtl.width() - 1
    assert rtl.geometry().bottom() < panel.height()
    capture(panel, path, check)
    panel.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare screenshots without writing files")
    args = parser.parse_args()
    app = reference_app()
    output = Path(__file__).resolve().parents[1] / "docs" / "themes"
    output.mkdir(parents=True, exist_ok=True)
    gallery = WidgetGallery()
    gallery.resize(1020, 716)
    gallery.show()
    for name, theme, density, page_id, tab in (
        ("comparison-light", "Light", "Comfortable", 4, 0),
        ("comparison-dark", "Dark", "Compact", 4, 0),
        ("comparison-native", "Light", "Native", 4, 0),
        ("controls-light", "Light", "Comfortable", 4, 1),
        ("views-dark", "Dark", "Comfortable", 4, 2),
        ("action-buttons", "Light", "Comfortable", 2, None),
        ("star-ratings", "Light", "Comfortable", 0, None),
    ):
        gallery.theme.setCurrentText(theme)
        gallery.density.setCurrentText(density)
        navigation = gallery.navigation.button(page_id)
        if not navigation.isChecked():
            navigation.click()
        if tab is None:
            navigation.setFocus()
        else:
            gallery.comparison.setCurrentIndex(tab)
            if tab == 0:
                gallery.comparison.file.setFocus()
        for _ in range(5):
            app.processEvents()
        page = gallery.pages.currentWidget()
        assert not page.verticalScrollBar().maximum() and not page.horizontalScrollBar().maximum(), name
        capture(gallery, output / f"{name}.png", args.check)
    gallery.close()
    gallery.deleteLater()
    app.sendPostedEvents(gallery, QtCore.QEvent.Type.DeferredDelete)
    apply_theme(app, "light", density="comfortable")
    switches = QtWidgets.QWidget()
    switches.setBackgroundRole(QtGui.QPalette.ColorRole.Base)
    row = QtWidgets.QHBoxLayout(switches)
    row.setContentsMargins(8, 4, 8, 4)
    row.addWidget(OnOffButton())
    row.addWidget(OnOffButton(checked=True))
    switches.show()
    app.processEvents()
    capture(switches, output / "on-off.png", args.check)
    switches.close()

    for density in ("native", "compact", "comfortable"):
        input_checks(app, output / f"inputs-{density}.png", density, args.check)


if __name__ == "__main__":
    main()
