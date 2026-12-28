"""End-to-end checks for the live design guide in the interactive gallery."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtWidgets

from pyqt_widget_kit import ACCENTS, Button, Label, RegexLineEdit, accent_color, design_metrics
from pyqt_widget_kit.gallery import WidgetGallery, _HeightLabel


def test_design_guide_tracks_geometry_and_sample_state():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    gallery = WidgetGallery()
    try:
        gallery.show()
        gallery.navigation.button(7).click()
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
