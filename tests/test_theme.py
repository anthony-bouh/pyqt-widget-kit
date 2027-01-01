"""Tests for native integration, scoped kit rules and application themes."""

import gc
import os
import weakref

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from pyqt_widget_kit import (
    AddButton, DeleteButton, DirectoryLineEdit, DynamicRowListWidget, EditableStringListWidget, FileLineEdit,
    FloatSlider, HistoryComboBox, IconButton,
    MultiSelectComboBox, OnOffButton, PillButton, RegexLineEdit, RemoveButton, SearchableComboBox, StringFilterLineEdit,
    apply_theme, restore_theme,
)
from pyqt_widget_kit.theme import _widget_stylesheet


@pytest.fixture
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    restore_theme(app)
    sheet, palette, font = app.styleSheet(), app.palette(), app.font()
    style = app.style().objectName()
    try:
        yield app
    finally:
        restore_theme(app)
        if app.style().objectName() != style:
            app.setStyle(style)
        app.setFont(font)
        app.setPalette(palette)
        app.setStyleSheet(sheet)
        app.processEvents()


def _settle(app):
    # A row's layout request can post another request to its parent.
    for _ in range(3):
        app.processEvents()


def _form():
    host = QtWidgets.QWidget()
    form = QtWidgets.QGridLayout(host)
    pairs = []
    for row, cls in enumerate((
        FileLineEdit, DirectoryLineEdit, RegexLineEdit, StringFilterLineEdit,
        SearchableComboBox, HistoryComboBox, MultiSelectComboBox,
    )):
        standard = QtWidgets.QLineEdit() if row < 4 else QtWidgets.QComboBox()
        kit = cls()
        if row >= 4:
            standard.addItems(["Alpha", "Beta"])
            kit.addItems(["Alpha", "Beta"])
        form.addWidget(standard, row, 0)
        form.addWidget(kit, row, 1)
        pairs.append((standard, kit))
    host.resize(740, 450)
    host.show()
    return host, pairs


def _check_alignment(pairs):
    for standard, kit in pairs:
        assert standard.height() == kit.height(), type(kit).__name__
        assert standard.y() == kit.y(), type(kit).__name__
        if isinstance(standard, QtWidgets.QLineEdit):
            editor = kit.findChild(QtWidgets.QLineEdit)
            assert editor.height() == standard.height()
            assert editor.fontMetrics().ascent() == standard.fontMetrics().ascent()
            assert editor.cursorRect().center().y() == standard.cursorRect().center().y()


def test_search_suggestions_match_the_dropdown_after_theme_changes(app):
    app.setStyle("Fusion")
    box = SearchableComboBox(max_visible_items=5)
    box.addItems([f"Sensor {i:03d}" for i in range(30)])
    box.setFixedWidth(640)
    box.move(10, 10)
    box.show()
    try:
        for theme, density in (("light", "comfortable"), ("dark", "dense"), ("light", "compact")):
            apply_theme(app, theme=theme, density=density)
            if density == "dense":
                box.setMaxVisibleItems(8)
                box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
                font = box.font()
                font.setPixelSize(18)
                box.setFont(font)
            _settle(app)
            box.showPopup()
            _settle(app)
            dropdown = box.view()
            size = dropdown.window().size()
            row_height = dropdown.sizeHintForRow(0)
            box.hidePopup()
            box.activateWindow()
            _settle(app)
            box.setFocus()
            box.lineEdit().selectAll()
            QTest.keyClicks(box, "sen")
            _settle(app)
            popup = box.completer().popup()
            assert popup.isVisible()
            assert popup.size() == size
            assert popup.sizeHintForRow(0) == row_height
            assert popup.iconSize() == dropdown.iconSize()
            assert popup.textElideMode() == dropdown.textElideMode()
            assert popup.layoutDirection() == dropdown.layoutDirection()
            assert box.completer().maxVisibleItems() == box.maxVisibleItems()
            assert popup.palette().base() == dropdown.palette().base()
            assert popup.palette().highlight() == dropdown.palette().highlight()
            QTest.keyClicks(box, "sor 029")
            _settle(app)
            assert popup.viewport().height() == row_height
            QTest.keyClick(box, Qt.Key.Key_Backspace)
            _settle(app)
            assert popup.size() == size
            QTest.keyClick(popup, Qt.Key.Key_Escape)
    finally:
        box.close()
        box.deleteLater()


@pytest.mark.parametrize("style", ["Fusion", "Windows"])
@pytest.mark.parametrize("custom_palette", [False, True])
def test_host_appearance_survives_widget_use(app, style, custom_palette):
    if not app.setStyle(style):
        pytest.skip(f"{style} is unavailable")
    if custom_palette:
        palette = app.palette()
        palette.setColor(QtGui.QPalette.ColorRole.ButtonText, QtGui.QColor("#4242cd"))
        palette.setColor(QtGui.QPalette.ColorRole.Highlight, QtGui.QColor("#76459e"))
        app.setPalette(palette)
    before = app.palette(), app.styleSheet(), app.font(), app.style()
    host, pairs = _form()
    try:
        _settle(app)
        _check_alignment(pairs)
        regex = pairs[2][1]
        regex.setText("[")
        regex.setFocus()
        multi = pairs[-1][1]
        multi.setSelectedItems(["Alpha"])
        multi.clearSelection()
        _settle(app)
        assert before == (app.palette(), app.styleSheet(), app.font(), app.style())
        palette = app.palette()
        palette.setColor(QtGui.QPalette.ColorRole.ButtonText, QtGui.QColor("#008587"))
        app.setPalette(palette)
        font = app.font()
        font.setPointSize(18)
        app.setFont(font)
        _settle(app)
        _check_alignment(pairs)
        assert regex.lineEdit().font().pointSize() == 18
        button = pairs[0][1].findChild(IconButton, "kitInputError")
        assert button.palette().buttonText().color() == palette.buttonText().color()
        assert app.styleSheet() == before[1]
    finally:
        host.close()


@pytest.mark.parametrize("style", ["Fusion", "Windows"])
def test_inline_actions_stay_square_and_clear_the_frame(app, style):
    if not app.setStyle(style):
        pytest.skip(f"{style} is unavailable")
    host, pairs = _form()
    try:
        pairs[2][1].setMultiRegexEnabled(True)
        pairs[2][1].setText("[")
        for mode in ("host", "kit", "native", "dense", "compact", "comfortable", "dense", "native"):
            if mode == "kit":
                app.setStyleSheet(_widget_stylesheet())
            elif mode != "host":
                apply_theme(app, density=mode)
            _settle(app)
            _check_alignment(pairs)
            for _, field in pairs[:4]:
                editor = field.findChild(QtWidgets.QLineEdit)
                frame = editor.style().pixelMetric(QtWidgets.QStyle.PixelMetric.PM_DefaultFrameWidth, None, editor)
                inside = editor.rect().adjusted(frame + 1, frame + 1, -frame - 1, -frame - 1)
                actions = [b for b in editor.findChildren(IconButton) if b.isVisible()]
                assert actions
                assert editor.textMargins().right() == sum(b.width() + editor.layout().spacing() for b in actions)
                for button in actions:
                    assert inside.contains(button.geometry())
                    assert button.width() == button.height()
                    icon = button.iconSize()
                    assert 0 < icon.width() == icon.height() <= button.width() - 6
                    if mode == "dense":
                        assert button.width() == 18
                        assert icon.width() == 12
    finally:
        host.close()


def test_action_buttons_follow_density_labels_and_destructive_color(app):
    app.setStyle("Fusion")
    host = QtWidgets.QWidget()
    layout = QtWidgets.QHBoxLayout(host)
    add = AddButton()
    remove = RemoveButton()
    delete = DeleteButton(text="Delete file", tooltip="Permanently delete this file")
    reference = QtWidgets.QPushButton("Delete file")
    reference.setIcon(delete.icon())
    for button in (add, remove, delete, reference):
        layout.addWidget(button)
    host.show()
    try:
        for mode, density in (("light", "compact"), ("dark", "comfortable"), ("light", "native")):
            apply_theme(app, theme=mode, density=density, error="#ec2769")
            _settle(app)
            assert add.width() == add.height() == remove.width() == remove.height()
            assert 0 < add.iconSize().width() <= add.width() - 6
            assert delete.height() == reference.height()
            assert delete.width() >= delete.sizeHint().width()
            assert delete.accessibleName() == "Delete file"
            add.setText("Add a measurement")
            _settle(app)
            assert add.height() == delete.height() and add.width() >= add.sizeHint().width()
            add.setText("")
            _settle(app)
            assert add.size() == remove.size() and add.toolTip() == "Add"

            def contains_error_color(button, state):
                image = button.icon().pixmap(32, 32, state).toImage()
                return any(
                    image.pixelColor(x, y) == QtGui.QColor("#ec2769")
                    for x in range(image.width()) for y in range(image.height())
                )

            assert contains_error_color(delete, QtGui.QIcon.Mode.Normal)
            assert not contains_error_color(remove, QtGui.QIcon.Mode.Normal)
            assert not contains_error_color(delete, QtGui.QIcon.Mode.Disabled)
    finally:
        host.close()


def test_fixed_icon_buttons_keep_their_size_under_host_button_rules(app):
    sheet = "QPushButton { min-width: 72px; min-height: 28px; }"
    app.setStyleSheet(sheet)
    button = IconButton("svg/trash.svg", button_size=20)
    flexible = IconButton("svg/check.svg", button_size=None, icon_size=15)
    flexible.setText("Apply")
    try:
        button.show()
        flexible.show()
        for rules in (sheet, sheet + _widget_stylesheet(), ""):
            app.setStyleSheet(rules)
            _settle(app)
            assert button.size() == QtCore.QSize(20, 20)
            assert button.iconSize().width() <= 14
            assert flexible.iconSize() == QtCore.QSize(15, 15)
            assert flexible.width() > flexible.height()
    finally:
        button.close()
        flexible.close()


_HOST_QSS = """
QWidget { color: #feeeb3; background: #0c1930; border: 2px solid #676682; padding: 4px; }
QLineEdit, QComboBox { color: #ebf8ff; background: #39386b; border: 2px solid #338af6; padding: 6px 12px; }
QPushButton { color: white; background: #39475a; padding: 12px; border: 3px solid #df702d; }
"""


def test_kit_sheet_preserves_other_controls_and_clears_nested_frames(app):
    app.setStyleSheet(_HOST_QSS)
    host, pairs = _form()
    try:
        unrelated = QtWidgets.QPushButton("Host button", host)
        unrelated.setObjectName("choiceButton")
        unrelated.show()
        controls = [std for std, _ in pairs] + [unrelated]

        def appearance():
            _settle(app)
            return [(w.sizeHint(), w.palette().text().color(), w.palette().button().color()) for w in controls]

        before = appearance()
        app.setStyleSheet(_HOST_QSS + "\n" + _widget_stylesheet())
        assert appearance() == before
        _check_alignment(pairs)
        field = pairs[0][1]
        field.setText("missing.invalid")
        _settle(app)
        assert field.frameWidth() == 0
        assert field.lineEdit().palette().text().color().name() == "#ebf8ff"
        assert field.lineEdit().textMargins().left() >= field._icon.width()
        assert field.lineEdit().textMargins().right() >= sum(b.width() for b in field.findChildren(IconButton))
        QTest.mouseClick(field._clear_button, Qt.MouseButton.LeftButton)
        _settle(app)
        assert field.text() == "" and field.lineEdit().textMargins().left() == 0
        _check_alignment(pairs)
    finally:
        host.close()


@pytest.mark.parametrize("size", [9, 18])
def test_theme_switches_on_a_live_form(app, size):
    app.setStyle("Fusion")
    font = app.font()
    font.setPointSize(size)
    app.setFont(font)
    host, pairs = _form()
    slider = FloatSlider()
    try:
        for mode, density, height, icon, gap in (
            ("light", "comfortable", 32, 16, 8), ("dark", "dense", 22, 12, 4), ("dark", "compact", 26, 14, 5),
            ("dark", "native", 0, 0, 0), ("light", "compact", 26, 14, 5),
        ):
            apply_theme(app, theme=mode, density=density, accent="#745bce", error="#c43753")
            _settle(app)
            _check_alignment(pairs)
            field = pairs[0][1]
            assert field.height() >= height
            if density != "native":
                assert field._browse_button.iconSize().width() == icon
                assert slider.layout().spacing() == gap
            assert host.palette().highlight().color().name() == "#745bce"
            original = field.height()
            field.setText("missing.invalid")
            _settle(app)
            assert field.height() == original
            assert field._error.palette().buttonText().color().name() == "#c43753"
            assert field._error.geometry().right() < field._browse_button.geometry().left()
            field.setText("")
            _settle(app)
            assert field.height() == original
    finally:
        host.close()
        slider.close()


def test_native_neutral_borders_match_the_qt_editor(app):
    app.setStyle("Fusion")
    host = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(host)
    line = QtWidgets.QLineEdit()
    pill = PillButton("Option")
    views = [QtWidgets.QListWidget(), EditableStringListWidget(), QtWidgets.QTextEdit(), QtWidgets.QPlainTextEdit()]
    frameless = QtWidgets.QListWidget()
    frameless.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    controls = [FileLineEdit(), QtWidgets.QComboBox(), QtWidgets.QPushButton("Apply"), pill, *views]
    for widget in (line, *controls, frameless):
        layout.addWidget(widget)
    host.show()

    def top_border(widget):
        image = widget.grab().toImage()
        return image.pixelColor(image.width() // 2, 0)

    try:
        _settle(app)
        widths = [view.frameWidth() for view in views]
        for mode in ("light", "dark"):
            apply_theme(app, theme=mode, density="native")
            host.setFocus()
            _settle(app)
            expected = top_border(line)
            assert expected.name() == app.palette().mid().color().name()
            for widget in controls:
                assert top_border(widget).name() == expected.name(), type(widget).__name__
            assert [view.frameWidth() for view in views] == widths
            assert frameless.frameWidth() == 0
            line.setFocus()
            _settle(app)
            assert top_border(line) != expected
            apply_theme(app, theme=mode, density="compact")
            _settle(app)
    finally:
        host.close()


def test_theme_keeps_windows_alive_only_during_restyle(app, monkeypatch):
    window = QtWidgets.QWidget()
    window.cycle = window
    ref = weakref.ref(window)
    set_sheet = app.setStyleSheet

    def restyle(sheet):
        nonlocal window
        window = None
        gc.collect()
        assert ref() is not None
        set_sheet(sheet)

    with monkeypatch.context() as patch:
        patch.setattr(app, "setStyleSheet", restyle)
        apply_theme(app, theme="dark")
    gc.collect()
    assert ref() is None


class _Hints(QtCore.QObject):
    colorSchemeChanged = QtCore.pyqtSignal(Qt.ColorScheme)

    def colorScheme(self):
        return Qt.ColorScheme.Unknown


@pytest.mark.parametrize(("name", "light", "dark"), [
    ("teal", "#086c66", "#61d5bf"),
    ("blue", "#215fc4", "#84b7ff"),
    ("plum", "#8144ae", "#d9a8ff"),
])
def test_named_accents_follow_system_and_survive_density_changes(app, monkeypatch, name, light, dark):
    hints = _Hints()
    monkeypatch.setattr(app, "styleHints", lambda: hints)
    rules = "QLabel#sample { border: $border solid $error; padding: $pad; }"
    apply_theme(app, theme="system", density="dense", accent=name, extra_qss=rules)
    assert app.palette().highlight().color().name() == light
    assert app.styleSheet().endswith("QLabel#sample { border: 1px solid #b42335; padding: 5px; }")
    apply_theme(app, theme="system", density="comfortable")
    assert hints.receivers(hints.colorSchemeChanged) == 1
    hints.colorSchemeChanged.emit(Qt.ColorScheme.Dark)
    assert app.palette().highlight().color().name() == dark
    assert app.styleSheet().endswith("QLabel#sample { border: 1px solid #ff8e9b; padding: 9px; }")
    apply_theme(app, theme="light", accent=None)
    assert hints.receivers(hints.colorSchemeChanged) == 0
    assert app.palette().highlight().color().name() == "#086c66"


def test_system_theme_lifecycle_and_override_order(app, monkeypatch):
    hints = _Hints()
    monkeypatch.setattr(app, "styleHints", lambda: hints)
    app.setStyleSheet(_HOST_QSS)
    original = app.palette()
    override = "QLineEdit#custom { color: #db82cf; }"
    apply_theme(app, theme="system", density="compact", accent="#3084bf", error="#bf3321", extra_qss=override)
    assert app.palette().base().color().lightness() > 128
    apply_theme(app, theme="system")
    assert hints.receivers(hints.colorSchemeChanged) == 1
    field = FileLineEdit()
    field.lineEdit().setObjectName("custom")
    field.setText("missing.invalid")
    field.show()
    try:
        for scheme in (Qt.ColorScheme.Dark, Qt.ColorScheme.Light, Qt.ColorScheme.Dark, Qt.ColorScheme.Unknown):
            hints.colorSchemeChanged.emit(scheme)
            _settle(app)
            assert (app.palette().base().color().lightness() < 128) == (scheme == Qt.ColorScheme.Dark)
            assert app.palette().highlight().color().name() == "#3084bf"
            assert field._error.palette().buttonText().color().name() == "#bf3321"
            assert field._browse_button.iconSize().width() == 14
            assert app.styleSheet().endswith(override)
            assert field.lineEdit().palette().text().color().name() == "#db82cf"
        with pytest.raises(ValueError):
            apply_theme(app, theme="light", accent="not-a-color")
        assert hints.receivers(hints.colorSchemeChanged) == 1
        apply_theme(app, theme="dark")
        assert hints.receivers(hints.colorSchemeChanged) == 0
        hints.colorSchemeChanged.emit(Qt.ColorScheme.Light)
        assert app.palette().base().color().lightness() < 128
        assert app.palette().highlight().color().name() == "#3084bf"
        apply_theme(app, theme="system", accent=None, error=None, extra_qss="")
        assert not app.styleSheet().endswith(override)
        assert app.palette().highlight().color().name() != "#3084bf"
        restore_theme(app)
        restore_theme(app)
        assert hints.receivers(hints.colorSchemeChanged) == 0
        assert app.styleSheet() == _HOST_QSS and app.palette() == original
    finally:
        field.close()


@pytest.mark.parametrize("density", ["native", "compact", "comfortable"])
def test_tooltips_and_menus_follow_the_host_palette(app, density):
    # Some platforms keep an independent system tooltip palette.
    app.setStyle("Fusion")
    original = QtWidgets.QToolTip.palette()
    custom = QtGui.QPalette(original)
    custom.setColor(QtGui.QPalette.ColorRole.ToolTipBase, QtGui.QColor("#db82cf"))
    QtWidgets.QToolTip.setPalette(custom)
    host = QtWidgets.QLineEdit()
    host.show()
    menu = host.createStandardContextMenu()
    try:
        for mode in ("light", "dark"):
            apply_theme(app, theme=mode, density=density)
            _settle(app)
            palette = app.palette()
            late = host.createStandardContextMenu()
            for popup in (menu, late):
                popup.resize(popup.sizeHint())
                image = popup.grab().toImage()
                bg = image.pixelColor(image.width() - 7, image.height() - 6)
                assert abs(bg.lightness() - palette.base().color().lightness()) < 15
            late.deleteLater()
            QtWidgets.QToolTip.showText(host.mapToGlobal(QtCore.QPoint(3, 3)), mode, host)
            _settle(app)
            tip = next(w for w in app.topLevelWidgets()
                       if isinstance(w, QtWidgets.QLabel) and w.windowType() == Qt.WindowType.ToolTip
                       and w.text() == mode)
            image = tip.grab().toImage()
            inset = round(2 * image.devicePixelRatio())
            assert image.pixelColor(inset, inset) == palette.base().color()
    finally:
        QtWidgets.QToolTip.hideText()
        QtWidgets.QToolTip.setPalette(original)
        menu.deleteLater()
        host.close()


def test_multi_select_popup_mouse_and_keyboard_after_switch(app):
    box = MultiSelectComboBox(items=["A", "B"])
    box.show()
    try:
        for mode in ("light", "dark"):
            apply_theme(app, theme=mode)
            _settle(app)
            QTest.mouseClick(box.button, Qt.MouseButton.LeftButton)
            _settle(app)
            assert box.popup.isVisible()
            assert box.search.palette().text().color() == app.palette().text().color()
            QTest.keyClick(box.search, Qt.Key.Key_Escape)
            assert not box.popup.isVisible()
            QTest.keyClick(box.button, Qt.Key.Key_Space)
            assert box.popup.isVisible()
            box.hidePopup()
    finally:
        box.close()


def test_reorderable_names_stay_frameless_at_themed_editor_height(app):
    names = EditableStringListWidget()
    names.addRow("Baseline")
    editor = names.itemWidget(names.item(0)).editors[0]
    reference = QtWidgets.QLineEdit()
    names.show()
    try:
        editor.setFocus()
        for theme, density in (("light", "comfortable"), ("dark", "compact")):
            apply_theme(app, theme=theme, density=density)
            _settle(app)
            frame = QtWidgets.QStyle.PixelMetric.PM_DefaultFrameWidth
            assert editor.style().pixelMetric(frame, None, editor) == 0
            assert reference.style().pixelMetric(frame, None, reference) > 0
            assert editor.height() == reference.sizeHint().height()
    finally:
        names.close()


def _drag_preview(rows):
    # Paint the selected row as Qt does for a drag, without a native drag loop.
    option = QtWidgets.QStyleOptionViewItem()
    rows.initViewItemOption(option)
    option.rect = QtCore.QRect(QtCore.QPoint(), rows.visualItemRect(rows.currentItem()).size())
    option.state |= QtWidgets.QStyle.StateFlag.State_Selected
    pixmap = QtGui.QPixmap(option.rect.size())
    pixmap.fill(Qt.GlobalColor.transparent)
    with QtGui.QPainter(pixmap) as painter:
        rows.itemDelegate().paint(painter, option, rows.currentIndex())
    return pixmap.toImage()


@pytest.mark.parametrize("theme,density", [("light", "native"), ("dark", "compact"), ("light", "comfortable")])
def test_moved_rows_keep_editor_background_and_show_values_in_drag_preview(app, theme, density):
    app.setStyle("Fusion")
    apply_theme(app, theme=theme, density=density)
    names = EditableStringListWidget()
    names.addRow("Baseline")
    names.addRow("Acquisition")
    mixed = DynamicRowListWidget(lambda: [QtWidgets.QLineEdit(), QtWidgets.QSpinBox()])
    mixed.from_list([["Probe A", 12], ["Probe B", 8]])
    for rows in (names, mixed):
        rows.resize(420, 120)
        rows.show()
        try:
            if density == "native":
                # Windows can leave the viewport transparent when switching styles.
                rows.viewport().setAutoFillBackground(False)
            rows.setCurrentRow(0)
            item = rows.currentItem()
            assert rows.model().moveRow(QtCore.QModelIndex(), 0, QtCore.QModelIndex(), 2)
            _settle(app)
            assert rows.item(1) is item and item.isSelected()
            editor = rows.itemWidget(item).editors[0]
            start = editor.mapTo(rows.viewport(), QtCore.QPoint(0, editor.height() // 2))
            image = rows.grab(rows.viewport().geometry()).toImage()
            scale = image.devicePixelRatio()
            y = int(start.y() * scale)
            gap = image.pixelColor(int((start.x() - 2) * scale), y)
            inside = image.pixelColor(int((start.x() + editor.width() - 20) * scale), y)
            assert gap == inside == rows.palette().base().color()

            original = _drag_preview(rows)
            assert original.pixelColor(start.x() - 2, original.height() // 2) == gap
            assert original.pixelColor(original.width() // 2, 1) != gap  # Selection outline
            editor.clear()
            assert _drag_preview(rows) != original
        finally:
            rows.close()


def test_plot_overlays_follow_palette_without_recoloring_data(app):
    from pyqt_widget_kit import ScatterFigureWidget

    chart = ScatterFigureWidget()
    chart.show()
    try:
        chart.add_points([0, 1, 2], [2, 1, 3], series_name="Samples", color="#3a71bf")
        chart.highlight_point(1, 1)
        chart.enable_crosshair(True)
        region = chart.add_vertical_region(0, 1)
        brush = QtGui.QBrush(QtGui.QColor("#739eb7"))
        custom = chart.add_vertical_region(1, 2, brush=brush)
        for theme in ("light", "dark"):
            apply_theme(app, theme=theme)
            _settle(app)
            palette = app.palette()
            assert chart._crosshair_label.color == palette.text().color()
            assert chart.highlight.opts["brush"].color() == palette.highlight().color()
            assert region.lines[0].pen.color() == palette.highlight().color()
            assert custom.brush == brush
            assert chart.curves[0].opts["symbolBrush"].color().name() == "#3a71bf"
    finally:
        chart.close()


def test_switch_track_matches_push_button_height_in_compact_and_comfortable_modes(app):
    host = QtWidgets.QWidget()
    layout = QtWidgets.QHBoxLayout(host)
    reference = QtWidgets.QPushButton("Apply")
    switches = (OnOffButton(), OnOffButton(text="Live updates"))
    for control in (reference, *switches):
        layout.addWidget(control)
    host.show()
    try:
        for point_size in (9, 18):
            font = host.font()
            font.setPointSize(point_size)
            host.setFont(font)
            for density in ("comfortable", "compact"):
                apply_theme(app, density=density)
                _settle(app)
                for switch in switches:
                    assert switch.height() == reference.height()
                    assert switch.sizeHint().height() == reference.sizeHint().height()
                    # The track itself should reach both edges, including with a label.
                    image = switch.grab().toImage()
                    x = round(switches[0].width() * image.devicePixelRatio() / 2)
                    for y in (0, image.height() - 1):
                        assert image.pixelColor(x, y) != image.pixelColor(0, y)
    finally:
        host.close()


@pytest.mark.parametrize("density", ["native", "dense"])
def test_switch_defaults_to_16px_and_respects_overrides(app, density):
    button = OnOffButton()
    host_size = button.sizeHint()
    apply_theme(app, density=density)
    assert button.sizeHint() == QtCore.QSize(36, 16)
    assert OnOffButton(button_size=24).sizeHint() == QtCore.QSize(54, 24)
    button.setSwitchHeight(22)
    assert button.sizeHint().height() == 22
    button.setSwitchHeight(None)
    assert button.sizeHint().height() == 16

    # A large label needs more space, but the track stays centered at 16 px.
    button.setText("Live updates")
    font = button.font()
    font.setPointSize(18)
    button.setFont(font)
    button.resize(button.sizeHint())
    assert button.height() >= button.fontMetrics().height() > 16
    image = button.grab().toImage()
    x = round(18 * image.devicePixelRatio())
    track = [y for y in range(image.height()) if image.pixelColor(x, y) != image.pixelColor(0, y)]
    assert len(track) == pytest.approx(16 * image.devicePixelRatio(), abs=1)

    restore_theme(app)
    assert OnOffButton().sizeHint() == host_size


def test_checked_switch_icon_tracks_the_button_foreground(app):
    button = OnOffButton(checked=True)
    button.show()
    try:
        for mode, density in (("dark", "compact"), ("light", "comfortable"), ("dark", "native")):
            apply_theme(app, theme=mode, density=density)
            _settle(app)
            assert button.isChecked()
            palette = button.palette()
            ink = palette.buttonText() if density == "native" else palette.highlightedText()
            image = button.icon().pixmap(32, 32, QtGui.QIcon.Mode.Normal, QtGui.QIcon.State.On).toImage()
            assert image.pixelColor(image.width() // 3, image.height() // 2) == ink.color()
            assert button.iconSize().width() <= button.width() - 6
    finally:
        button.close()


@pytest.mark.parametrize("density", ["native", "dense", "compact", "comfortable"])
def test_switch_thumb_and_track_follow_state_and_layout(app, density):
    apply_theme(app, theme="light", density=density)
    button = OnOffButton()
    button.show()
    white = QtGui.QColor(Qt.GlobalColor.white)

    def sides():
        image = button.grab().toImage()
        y = image.height() // 2
        # Both ends are solid across the middle, including the exposed track.
        for start, end in ((0.13, 0.28), (0.72, 0.87)):
            band = range(round(image.width() * start), round(image.width() * end))
            assert len({image.pixel(x, y) for x in band}) == 1
        return [image.pixelColor(round(image.width() * x), y) for x in (0.32, 0.68)]

    try:
        _settle(app)
        assert button.width() > button.height()
        left, right = sides()
        assert left == white and right != white and right.saturation() == 0
        with QtCore.QSignalBlocker(button):
            button.setChecked(True)
        left, right = sides()
        assert left.saturation() > 0 and right == white
        button.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        left, right = sides()
        assert left == white and right.saturation() > 0

        # A silent restore should snap to the requested state, even in mid-slide.
        button.click()
        with QtCore.QSignalBlocker(button):
            button.setChecked(True)
        assert sides()[0] == white
    finally:
        button.close()
