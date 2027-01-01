"""Integration checks for ordinary Qt and kit controls in the same form."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets

import pyqt_widget_kit as kit


@pytest.fixture
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    kit.restore_theme(app)
    original_style = app.style().name()
    original_font = app.font()
    app.setStyle("Fusion")
    font = app.font()
    font.setPixelSize(11)
    app.setFont(font)
    try:
        yield app
    finally:
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        kit.restore_theme(app)
        app.setStyle(original_style)
        app.setFont(original_font)


def settle(app):
    for _ in range(4):
        app.processEvents()


@pytest.mark.parametrize("style", ["Fusion", "Windows", "windowsvista", "windows11"])
def test_mixed_form_tracks_density_and_restores_defaults(app, style):
    if not app.setStyle(style):
        pytest.skip(f"{style} is unavailable")
    host = QtWidgets.QWidget()
    form = kit.FormLayout(host)
    icon = kit.IconButton("svg/folder.svg")
    explicit = kit.AddButton(button_size=19, icon_size=11)
    tool = QtWidgets.QToolButton()
    tool.setIcon(icon.icon())
    query = kit.RegexLineEdit(clear_button=True)
    query.setText("record")
    switch = kit.OnOffButton("Enable")
    controls = [
        QtWidgets.QPushButton("Cancel"), tool, icon, kit.ConfirmButton("Apply"), kit.AddButton(),
        kit.IconButton("svg/check.svg", text="Confirm", button_size=None), kit.Button("Back"),
        kit.PillButton("Active"), switch, kit.StarRatingWidget(),
        QtWidgets.QLineEdit(), QtWidgets.QComboBox(), QtWidgets.QSpinBox(), QtWidgets.QDoubleSpinBox(),
        QtWidgets.QDateEdit(), kit.DateLineEdit(), kit.SearchableComboBox(), kit.FileLineEdit(), kit.DirectoryLineEdit(),
        kit.DurationLineEdit(), kit.ExpressionLineEdit(), kit.QuantityLineEdit(),
        kit.RangeListLineEdit(), kit.TimeLineEdit(), kit.VectorLineEdit(),
        kit.StringFilterLineEdit(), query, kit.MultiSelectComboBox(), kit.FloatSlider(),
    ]
    for control in [*controls, explicit]:
        form.addRow(type(control).__name__, control)
    try:
        host.resize(620, 1300)
        host.show()
        settle(app)
        original = controls[0].sizeHint(), icon.size()
        assert kit.design_metrics() is None
        for density, target in [("dense", 22), ("comfortable", 32), ("compact", 26), ("dense", 22)]:
            for theme in ("light", "dark"):
                kit.apply_theme(app, theme=theme, density=density)
                settle(app)
                metrics = kit.design_metrics()
                assert metrics == kit.design_metrics(density=density)
                assert metrics.control_height == target
                for widget in controls:
                    expected = 16 if widget is switch and density == "dense" else target
                    assert widget.height() == expected, (density, type(widget).__name__, widget.height())
                assert icon.width() == icon.height() == icon.sizeHint().height()
                assert icon.iconSize().width() == metrics.icon_size
                assert explicit.size() == QtCore.QSize(19, 19)
                assert explicit.iconSize() == QtCore.QSize(11, 11)
                assert query.clearButton().iconSize().width() == metrics.inline_icon_size
                assert query.clearButton().height() < query.height()
                assert query.lineEdit().rect().contains(query.clearButton().geometry())
        kit.restore_theme(app)
        settle(app)
        assert kit.design_metrics() is None
        assert original == (controls[0].sizeHint(), icon.size())
    finally:
        host.close()
        host.deleteLater()


def test_room_for_larger_fonts(app):
    font = app.font()
    font.setPixelSize(25)
    app.setFont(font)
    for density in ("dense", "compact", "comfortable"):
        kit.apply_theme(app, theme="system", density=density)
        metrics = kit.design_metrics()
        for field in (kit.Button("Next"), kit.AddButton(), kit.AddButton("Add"), kit.FileLineEdit(),
                      QtWidgets.QLineEdit(), QtWidgets.QSpinBox(), kit.OnOffButton(), kit.StarRatingWidget()):
            field.ensurePolished()
            if density == "dense" and isinstance(field, kit.OnOffButton):
                assert field.sizeHint().height() == 16
            else:
                assert field.sizeHint().height() >= metrics.control_height
                assert field.sizeHint().height() >= field.fontMetrics().height() + 4
            if isinstance(field, kit.Button):
                assert field.sizeHint().height() == metrics.height_for(field)
            field.deleteLater()


@pytest.mark.parametrize("density", ["dense", "compact"])
def test_fractional_font_metrics_match_qt_button_height(app, density):
    kit.apply_theme(app, density=density)
    font = QtGui.QFont("Arial")
    font.setHintingPreference(QtGui.QFont.HintingPreference.PreferNoHinting)
    reference = QtWidgets.QPushButton("Next")
    controls = [kit.AddButton(), kit.StarRatingWidget()]
    if density == "compact":
        controls.append(kit.OnOffButton())
    for pixels in (16, 18, 19, 25, 30):
        font.setPixelSize(pixels)
        for widget in (reference, *controls):
            widget.setFont(font)
            widget.ensurePolished()
        expected = reference.sizeHint().height()
        for widget in controls:
            assert widget.sizeHint().height() == expected, (pixels, type(widget).__name__)


def test_variant_feedback_preserves_dimensions(app):
    with pytest.raises(ValueError, match="variant"):
        kit.Button("Bad", variant="invalid")
    with pytest.raises(ValueError, match="density"):
        kit.design_metrics(density="invalid")
    host = QtWidgets.QWidget()
    row = kit.HBoxLayout(host)
    buttons = [kit.Button("Sample", variant=name) for name in ("default", "primary", "danger", "flat", "subtle")]
    for button in buttons:
        row.addWidget(button)
    host.show()
    try:
        for density in ("native", "dense", "compact", "comfortable"):
            for theme in ("light", "dark"):
                kit.apply_theme(app, theme=theme, density=density, error="#d34442")
                settle(app)
                hints = [button.sizeHint() for button in buttons]
                assert len({hint.height() for hint in hints}) == 1
                assert buttons[1].palette().buttonText().color() == app.palette().highlightedText().color()
                assert buttons[2].palette().buttonText().color() == QtGui.QColor("#d34442")
                assert buttons[3].isFlat()
                for button, hint in zip(buttons, hints):
                    button.setFocus()
                    button.setDown(True)
                    assert button.sizeHint() == hint
                    button.setDown(False)
                    button.setDisabled(True)
                    assert button.sizeHint() == hint
                    button.setEnabled(True)
    finally:
        host.close()
        host.deleteLater()
