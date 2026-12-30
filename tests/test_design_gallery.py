"""End-to-end checks for the live design guide in the interactive gallery."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtTest import QTest

from pyqt_widget_kit import ACCENTS, Button, FormattedLineEdit, Label, RegexLineEdit, accent_color, design_metrics
from pyqt_widget_kit.gallery import WidgetGallery, _HeightLabel


def test_dense_gallery_tightens_existing_forms_and_restores_spacing():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    gallery = WidgetGallery()
    try:
        gallery.resize(1020, 716)
        gallery.show()
        gallery.navigation.button(5).click()
        page = gallery.pages.currentWidget().widget().layout()
        card = page.itemAt(2).widget().layout()
        grid = card.itemAt(1).layout()
        first = grid.itemAtPosition(0, 1).widget()
        second = grid.itemAtPosition(1, 1).widget()
        comparison = gallery.comparison.widget(0).layout()
        for density in ("Dense", "Compact", "Dense", "Native", "Comfortable"):
            gallery.density.setCurrentText(density)
            for _ in range(4):
                app.processEvents()
            gap = second.y() - first.geometry().bottom() - 1
            if density == "Dense":
                assert gap == grid.spacing() == card.spacing() == 4
                assert first.height() == design_metrics().height_for(first)
                assert page.spacing() == page.contentsMargins().left() == card.contentsMargins().top() == 8
                assert comparison.verticalSpacing() == comparison.horizontalSpacing() == 4
            else:
                assert (grid.spacing(), card.spacing(), page.spacing()) == (10, 13, 16)
                assert (page.contentsMargins().left(), card.contentsMargins().top()) == (26, 15)
                assert (comparison.horizontalSpacing(), comparison.verticalSpacing()) == (14, 9)
    finally:
        gallery.close()
        gallery.deleteLater()
        app.sendPostedEvents(gallery, QtCore.QEvent.Type.DeferredDelete)


def test_formatted_examples_and_keyboard_order():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    gallery = WidgetGallery()
    try:
        gallery.show()
        next(button for button in gallery.navigation.buttons() if button.text() == "Formatted inputs").click()
        app.processEvents()
        page = gallery.pages.currentWidget()
        fields = page.findChildren(FormattedLineEdit)
        examples = page.findChildren(Button)
        assert len(fields) == 7 and len(examples) == 14
        for button in examples:
            button.click()
            field = app.focusWidget()
            assert field in fields and field.hasAcceptableInput() and field.value() is not None
            assert field.selectedText() == field.text()
        fields[0].setFocus()
        for field in fields[1:]:
            QTest.keyClick(app.focusWidget(), QtCore.Qt.Key.Key_Tab)
            assert field.hasFocus()
    finally:
        gallery.close()
        gallery.deleteLater()
        app.sendPostedEvents(gallery, QtCore.QEvent.Type.DeferredDelete)


def test_design_guide_tracks_geometry_and_sample_state():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    gallery = WidgetGallery()
    try:
        gallery.show()
        next(button for button in gallery.navigation.buttons() if button.text() == "Design guide").click()
        page = gallery.pages.currentWidget()
        buttons = {button.text(): button for button in page.findChildren(Button) if button.text()}
        assert set(buttons) == {"Save", "Cancel", "Clear", "Reset", "Hide preview"}
        measured = page.findChildren(_HeightLabel)
        fields = {type(w.buddy()).__name__: w.buddy() for w in page.findChildren(Label) if w.buddy()}
        assert len(measured) == len(fields) == 6
        for density, theme in (("Dense", "Light"), ("Comfortable", "Dark"), ("Dense", "Dark")):
            gallery.density.setCurrentText(density)
            gallery.theme.setCurrentText(theme)
            for _ in range(3):
                app.processEvents()
            assert len({(button.width(), button.height()) for button in buttons.values()}) == 1
            assert buttons["Save"].width() >= design_metrics().button_min_width
            for label in measured:
                assert label.text() == f"{fields[label.toolTip()].height()} px"

            summary = page.findChild(Label, "profileSummary")
            assert f"Height {design_metrics().control_height} px" in summary.text()
            for accent in ACCENTS:
                gallery.accent.setCurrentText(accent.title())
                app.processEvents()
                assert accent_color(accent, theme.lower()) in summary.text()

        name = fields["LineEdit"]
        pattern = page.findChild(RegexLineEdit)
        error = next(w for w in page.findChildren(Label) if w.property("variant") == "error")
        title = next(w for w in page.findChildren(Label) if w.property("variant") == "title")
        name.setText("Evening run")
        assert title.text() == name.text()
        pattern.setCaseSensitivity(False)
        buttons["Save"].click()
        buttons["Clear"].click()
        assert name.text() == ""
        pattern.setText("[")
        assert error.isVisible() and not buttons["Save"].isEnabled()
        buttons["Cancel"].click()
        assert name.text() == "Evening run" and pattern.isValid() and not pattern.isCaseSensitive()
        assert not error.isVisible() and buttons["Save"].isEnabled()
        toggle = buttons["Hide preview"]
        toggle.click()
        assert not title.isVisible() and toggle.text() == "Show preview"
        buttons["Reset"].click()
        toggle.click()
        assert title.isVisible() and title.text() == "Morning run"
    finally:
        gallery.close()
        gallery.deleteLater()
        app.sendPostedEvents(gallery, QtCore.QEvent.Type.DeferredDelete)
