"""Run the interactive gallery with python -m pyqt_widget_kit.gallery."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from . import (
    ACCENTS, DENSITIES, THEMES, CheckBox, ComboBox, DoubleSpinBox, GridLayout, LineEdit, SpinBox, design_metrics,
    AddButton, AutoWidthComboBox, BaseFigureWidget, BrowseButton, Button, ClearButton, ConfirmButton,
    DateLineEdit, DeleteButton, DirectoryLineEdit, DuplicateButton, DurationLineEdit, DynamicRowListWidget,
    EditableStringListWidget, ExpressionLineEdit, FigureSettingsPanel, FileLineEdit, FloatSlider, FormattedLineEdit,
    HBoxLayout, HistoryComboBox, HorizontalSlider, IconButton, IconMenuButton, Label, LineEditListWidget, MultiSelectComboBox,
    OnOffButton, OpenAIRegexAssistant, PillButton, PillSelector, QuantityLineEdit,
    RangeListLineEdit, RangeSlider, RegexLineEdit, RemoveButton,
    RightLeftButton, ScatterFigureWidget, SearchableComboBox, StarRatingWidget, StringFilterLineEdit, TimeLineEdit,
    UpDownButton, VBoxLayout, VectorLineEdit, apply_theme, equalize_widths, restore_theme, value_adapter,
)
from ._comparison import ComparisonTabs
from .theme import _widget_stylesheet
from ._gallery_layouts import GallerySpacing
from ._icon_browser import IconBrowser
from .design.density import _density, _metrics_changed


_SWITCH_HEIGHTS = range(16, 33, 2)
_REGEX_EXAMPLES = {
    "Temperature sensors": "Match sensor_temp_ followed by exactly three digits",
    "Pressure sensors": "Match names starting with sensor_pressure_",
    "Motor speed": "Match motor_speed_ IDs ending in an odd digit",
}
# Put near matches alongside the original examples so small edits are easy to see.
_REGEX_SAMPLES = (
    "sensor_temp_001", "sensor_temp_024", "sensor_pressure_003", "motor_speed_001",
    "sensor_temp_01", "sensor_temp_0001", "sensor_temp_012_backup", "SENSOR_TEMP_001",
    "sensor_temp_12A", "sensor_temp_", "sensor-temp-001", "sensor.temp.001",
    "zone2_sensor_temp_001", "sensor_pressure_003.csv", "sensor_pressure_low", "Sensor_Pressure_003",
    "motor_speed_002", "motor_speed_001_rpm", "MOTOR_SPEED_001", "line1/motor_speed_007",
) + tuple(
    f"{channel}_{number:03d}"
    for number in (0, 7, 8, 15, 42, 99, 100, 256, 501, 999)
    for channel in (
        "sensor_temp", "sensor_pressure", "motor_speed", "sensor_humidity",
        "motor_current", "pump_flow", "valve_position", "sensor_voltage",
    )
)

_GALLERY_STYLE = """
QFrame#sidebar, QFrame#card, QFrame#activity { background: palette(base); }
QFrame#sidebar { border-right: 1px solid palette(mid); }
QFrame#activity { border-top: 1px solid palette(mid); }
QFrame#card { border: 1px solid palette(mid); border-radius: 12px; }
QLabel#brand { font-size: 15pt; font-weight: 700; }
QLabel#title { font-size: 19pt; font-weight: 700; }
QLabel#cardTitle { font-size: 11pt; font-weight: 600; }
QLabel#section { font-size: 8pt; font-weight: 700; letter-spacing: 1px; color: palette(highlight); }
QLabel#logo {
    border-radius: 9px; font-size: 13pt; font-weight: 700;
    color: palette(highlighted-text); background: palette(highlight);
}
IconButton#nav {
    text-align: left; padding: 7px 10px; background: transparent;
    border-radius: 7px; border: 1px solid transparent;
}
IconButton#nav:hover { background: palette(button); }
IconButton#nav:checked {
    background: palette(alternate-base); color: palette(button-text);
    border-left: 3px solid palette(highlight); padding-left: 8px;
}
IconButton#nav:focus { border-color: palette(highlight); }
QScrollArea#page { background: transparent; border: none; }
"""


def _label(text: str, role: str) -> QtWidgets.QLabel:
    label = Label(text)
    label.setObjectName(role)
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


def _combo(labels: list[str]) -> QtWidgets.QComboBox:
    box = ComboBox()
    box.addItems(labels)
    return box


def _channel_model(parent: QtCore.QObject) -> QtCore.QStringListModel:
    measurements = [
        "Temperature", "Pressure", "Voltage", "Humidity", "Amplitude",
        "Average", "Baseline", "Frequency", "Phase", "Power spectrum",
    ]
    channels = [f"{name} · Sensor {number:04d}" for name in measurements for number in range(1, 1001)]
    return QtCore.QStringListModel(measurements + channels, parent)


def _card(page: QtWidgets.QVBoxLayout, title: str, stretch: int = 0, *, spacing: int = 13) -> QtWidgets.QVBoxLayout:
    frame = QtWidgets.QFrame()
    frame.setObjectName("card")
    layout = QtWidgets.QVBoxLayout(frame)
    GallerySpacing(layout, spacing, (18, 15, 18, 18))
    layout.addWidget(_label(title, "cardTitle"))
    page.addWidget(frame, stretch)
    return layout


def _field(layout: QtWidgets.QVBoxLayout, name: str, widget: QtWidgets.QWidget) -> None:
    row = QtWidgets.QHBoxLayout()
    label = Label(name)
    label.setMinimumWidth(max(102, label.fontMetrics().horizontalAdvance("Comparison") + 12))
    label.setBuddy(widget)
    row.addWidget(label, 0, Qt.AlignmentFlag.AlignVCenter)
    row.addWidget(widget, 1)
    layout.addLayout(row)


class _HeightLabel(Label):
    """Report the measured height, including changes to the host font or theme."""

    def __init__(self, field: QtWidgets.QWidget):
        super().__init__(variant="caption")
        self.setToolTip(type(field).__name__)
        field.installEventFilter(self)

    def eventFilter(self, field, event):
        if event.type() == QtCore.QEvent.Type.Resize:
            self.setText(f"{event.size().height()} px")
        return False


class _ProfileLabel(Label):
    """Show the active profile and resolved highlight as the host changes."""

    def __init__(self):
        super().__init__(variant="caption")
        self.setObjectName("profileSummary")
        self.setWordWrap(True)

    def event(self, event):
        handled = super().event(event)
        if event.type() in (QtCore.QEvent.Type.Show, QtCore.QEvent.Type.StyleChange, QtCore.QEvent.Type.PaletteChange):
            m = design_metrics()
            sizes = (f"Height {m.control_height} px   -   Gap {m.spacing} px   -   Margin {m.margin} px"
                     if m else "Native control sizes and spacing")
            self.setText(f"{sizes}   -   Accent {self.palette().highlight().color().name()}")
        return handled


class _SignalPreview(QtWidgets.QWidget):
    """Display the effect of gain, time range and opacity on one sample signal."""

    def __init__(self, gain: FloatSlider, interval: RangeSlider, opacity: HorizontalSlider) -> None:
        super().__init__()
        self.gain, self.interval, self.opacity = gain, interval, opacity
        self.setFixedHeight(110)
        self.setAccessibleName("Signal preview")
        for signal in (gain.valueChanged, interval.valuesChanged, opacity.valueChanged):
            signal.connect(self.update)
        x = np.linspace(0, 120, 721)
        self.samples = np.sin(1.6*x) * (0.32 + 0.68*np.sin(0.13*x)**2)

    def paintEvent(self, event) -> None:
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        accent = self.palette().highlight().color()
        painter.setBrush(self.palette().alternateBase())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 7, 7)
        width, mid = self.width(), self.height() / 2
        start, end = [width * v / 120 for v in self.interval.values()]
        fill = QtGui.QColor(accent)
        fill.setAlpha(30)
        painter.fillRect(QtCore.QRectF(start, 0, end - start, self.height()), fill)
        painter.setPen(self.palette().mid().color())
        painter.drawLine(0, int(mid), width, int(mid))
        painter.setPen(accent)
        for x in (start, end):
            painter.drawLine(int(x), 0, int(x), self.height())
        amplitude = mid * 0.42 * 10 ** (self.gain.value() / 20)
        points = QtGui.QPolygonF([
            QtCore.QPointF(width * i / (len(self.samples) - 1), mid - amplitude * sample)
            for i, sample in enumerate(self.samples)
        ])
        painter.setOpacity(self.opacity.value() / 100)
        painter.setPen(QtGui.QPen(self.palette().text(), 1.4))
        painter.drawPolyline(points)
        painter.setClipRect(QtCore.QRectF(start, 0, end - start, self.height()))
        painter.setPen(QtGui.QPen(accent, 2))
        painter.drawPolyline(points)
        painter.end()


class WidgetGallery(QtWidgets.QWidget):
    """Live examples with shared appearance controls and a signal readout."""

    def __init__(self) -> None:
        super().__init__()
        self._host_sheet = QtWidgets.QApplication.instance().styleSheet()
        self.setWindowTitle("PyQt Widget Kit  ·  Gallery")
        self.setStyleSheet(_GALLERY_STYLE)
        # Leave space for the comparison grid when the host uses larger fonts.
        extra = max(0, self.fontMetrics().height() - 17)
        screen = self.screen().availableGeometry()
        self.resize(min(1020 + 26 * extra, max(1020, screen.width() - 50)),
                    min(716 + 15 * extra, max(716, screen.height() - 80)))
        root = QtWidgets.QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        sidebar = QtWidgets.QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setMinimumWidth(196)
        nav = QtWidgets.QVBoxLayout(sidebar)
        GallerySpacing(nav, 5, (16, 22, 16, 18))
        brand = QtWidgets.QHBoxLayout()
        logo = _label("Qt", "logo")
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.addWidget(logo)
        brand.addWidget(_label("Widget Kit", "brand"))
        brand.addStretch()
        nav.addLayout(brand)
        root.addWidget(sidebar)
        content = QtWidgets.QVBoxLayout()
        content.setSpacing(0)
        root.addLayout(content, 1)
        self.pages = QtWidgets.QStackedWidget()
        content.addWidget(self.pages, 1)
        activity = QtWidgets.QFrame()
        activity.setObjectName("activity")
        activity_layout = QtWidgets.QHBoxLayout(activity)
        GallerySpacing(activity_layout, 15, (24, 14, 24, 14), sections=True)
        activity_layout.addWidget(_label("LAST CHANGE", "section"))
        self.status = _label("Adjust a control to see its value here.", "result")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        activity_layout.addWidget(self.status, 1)
        content.addWidget(activity)
        self.navigation = QtWidgets.QButtonGroup(self)
        self.navigation.idClicked.connect(self._show_page)
        self._channel_model = _channel_model(self)
        for index, (name, icon, build) in enumerate((
            ("Values & choices", "bars-progress", self._values),
            ("Files & filters", "folder", self._files),
            ("Menus & buttons", "dots", self._menus),
            ("Editable lists", "text", self._lists),
            ("Qt comparison", "grip-lines-vertical", self._comparison),
            ("Formatted inputs", "edit", self._formatted_inputs),
            ("Line chart", "analytics", self._line_chart),
            ("Scatter plot", "square-crosshair", self._scatter_plot),
            ("Design guide", "letter-case", self._design_guide),
            ("Icons", "star", self._icons),
        )):
            if index == 0 or build == self._line_chart:
                nav.addSpacing(18)
                nav.addWidget(_label("CONTROLS" if index == 0 else "CHARTS", "section"))
            elif build == self._design_guide:
                nav.addStretch(1)
                nav.addSpacing(16)
                nav.addWidget(_label("APPEARANCE", "section"))
            button = IconButton(f"svg/{icon}.svg", button_size=None, icon_size=15)
            button.setText(name.replace("&", "&&"))
            button.setObjectName("nav")
            button.setCheckable(True)
            button.setChecked(index == 0)
            self.navigation.addButton(button, index)
            nav.addWidget(button)
            area = QtWidgets.QScrollArea()
            area.setObjectName("page")
            area.setWidgetResizable(True)
            body = QtWidgets.QWidget()
            page = QtWidgets.QVBoxLayout(body)
            GallerySpacing(page, 12 if build == self._files else 16, (26, 22, 26, 26), sections=True)
            page.addWidget(_label(name, "title"))
            build(page)
            if build in (self._values, self._files, self._menus, self._lists, self._formatted_inputs):
                page.addStretch()
            area.setWidget(body)
            self.pages.addWidget(area)

        self.integration = _combo(["Application theme", "Kit only", "Host defaults"])
        self.theme = _combo([mode.title() for mode in THEMES])
        self.theme.setCurrentText("Light")
        self.density = _combo([density.title() for density in DENSITIES])
        self.density.setCurrentText("Comfortable")
        self.accent = _combo([preset.title() for preset in ACCENTS])
        for name, field in (("Styling", self.integration), ("Theme", self.theme),
                            ("Density", self.density), ("Accent", self.accent)):
            field.setAccessibleName(name)
            field.setToolTip(name)
            field.currentIndexChanged.connect(self._apply_appearance)
            nav.addWidget(field)
        self._apply_appearance()

    def _apply_appearance(self) -> None:
        app = QtWidgets.QApplication.instance()
        mode = self.integration.currentIndex()
        for field in (self.theme, self.density, self.accent):
            field.setEnabled(mode == 0)
        if mode:
            restore_theme(app)
            kit = "\n" + _widget_stylesheet() if mode == 1 else ""
            app.setStyleSheet(self._host_sheet + kit)
            return
        apply_theme(app, theme=self.theme.currentText().lower(), density=self.density.currentText().lower(),
                    accent=self.accent.currentText().lower())

    def closeEvent(self, event) -> None:
        app = QtWidgets.QApplication.instance()
        restore_theme(app)
        app.setStyleSheet(self._host_sheet)
        super().closeEvent(event)

    def _show_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        if self.comparison.isVisible() and self.comparison.currentIndex() == 0:
            self.comparison.file.setFocus()

    def _channel_search(self) -> SearchableComboBox:
        search = SearchableComboBox()
        search.setModel(self._channel_model)
        # All rows are single-line text. Avoid measuring every row on theme changes.
        search.view().setUniformItemSizes(True)
        search.completer().popup().setUniformItemSizes(True)
        return search

    def _comparison(self, page) -> None:
        self.comparison = ComparisonTabs(self._channel_search())
        page.addWidget(self.comparison, 1)
        self._watch(self.comparison.file.textChanged, "File")
        self._watch(self.comparison.conditions.textChanged, "Conditions")

    def _icons(self, page) -> None:
        self.icon_browser = IconBrowser()
        page.addWidget(self.icon_browser, 1)
        self._watch(self.icon_browser.codeCopied, "Copied")

    def _watch(self, signal, name: str) -> None:
        def update(*values):
            value = ", ".join(str(item) for item in values)
            self.status.setText(f"{name}   ·   {value or 'Empty'}")
        signal.connect(update)

    def _design_guide(self, page: QtWidgets.QVBoxLayout) -> None:
        layout = _card(page, "Control heights")
        layout.addWidget(_ProfileLabel())
        grid = GridLayout()
        layout.addLayout(grid)
        name = LineEdit("Morning run")
        source = self._channel_search()
        count = SpinBox()
        count.setRange(1, 1000)
        count.setValue(100)
        interval = DoubleSpinBox()
        interval.setSuffix(" ms")
        interval.setRange(0.01, 1000)
        interval.setValue(2.5)
        trigger = _combo(["Manual", "Timed", "Continuous"])
        pattern = RegexLineEdit(clear_button=True)
        pattern.setText("^sensor")
        fields = (
            ("Run name", name), ("Pattern", pattern), ("Trigger", trigger),
            ("Channel", source), ("Samples", count), ("Interval", interval),
        )
        for i, (caption, field) in enumerate(fields):
            row, side = divmod(i, 2)
            column = side * 3
            label = Label(caption)
            label.setBuddy(field)
            field.setAccessibleName(caption)
            grid.addWidget(label, row, column)
            grid.addWidget(field, row, column + 1)
            grid.addWidget(_HeightLabel(field), row, column + 2)
            grid.setColumnStretch(column + 1, 1)
        error = Label("Enter a valid regular expression before saving.", variant="error")
        layout.addWidget(error)

        layout = _card(page, "Button variants")
        actions = HBoxLayout()
        layout.addLayout(actions)
        variants = (
            ("Save", "primary"), ("Cancel", "default"), ("Clear", "danger"),
            ("Reset", "subtle"), ("Hide preview", "flat"),
        )
        buttons = []
        for text, variant in variants:
            button = Button(text, variant=variant)
            buttons.append(button)
            align = Qt.AlignmentFlag.AlignHCenter
            column = VBoxLayout()
            column.addWidget(Label(variant.title(), variant="caption"), 0, align)
            column.addWidget(button, 0, align)
            actions.addLayout(column)
        equalize_widths(*buttons)
        save, cancel, clear, reset, preview = buttons
        preview.setCheckable(True)
        preview_card = _card(page, "Typography")
        heading = Label(variant="title")
        heading.setTextFormat(Qt.TextFormat.PlainText)
        heading.setWordWrap(True)
        channel = Label(variant="section")
        channel.setTextFormat(Qt.TextFormat.PlainText)
        details = Label()
        typography = VBoxLayout()
        preview_card.addLayout(typography)
        typography.addWidget(heading)
        typography.addWidget(channel)
        typography.addWidget(details)
        typography.addWidget(Label("Changes are saved in memory for this session.", variant="caption"))
        preview.toggled.connect(preview_card.parentWidget().setHidden)
        preview.toggled.connect(lambda hidden: preview.setText("Show preview" if hidden else "Hide preview"))

        adapters = [value_adapter(field) for _, field in fields]

        def snapshot():
            return [field.read() for field in adapters], pattern.isRegexEnabled(), pattern.isCaseSensitive()

        defaults = saved = snapshot()

        def refresh():
            heading.setText(name.text() or "Untitled run")
            channel.setText(source.currentText())
            unit = "sample" if count.value() == 1 else "samples"
            details.setText(f"{trigger.currentText()} trigger, {count.text()} {unit} every {interval.text()}")
            save.setEnabled(pattern.isValid())
            error.setVisible(not pattern.isValid())

        def restore(state, message):
            values, regex, match_case = state
            pattern.setRegexEnabled(regex)
            pattern.setCaseSensitivity(match_case)
            for field, value in zip(adapters, values):
                field.write(value, notify=False)
            refresh()
            self.status.setText(message)

        def commit():
            nonlocal saved
            saved = snapshot()
            self.status.setText("Saved the sample settings in memory.")

        for field in adapters:
            field.changed.connect(refresh)
        pattern.validityChanged.connect(refresh)
        save.clicked.connect(commit)
        cancel.clicked.connect(lambda: restore(saved, "Restored the saved settings."))
        cleared = (["", "", "Manual", "", 1, 0.01], True, True)
        clear.clicked.connect(lambda: restore(cleared, "Cleared the sample settings."))
        reset.clicked.connect(lambda: restore(defaults, "Restored the example defaults."))
        refresh()
        page.addStretch()

    def _values(self, page) -> None:
        layout = _card(page, "Numeric sliders")
        gain = FloatSlider(minimum=-12, maximum=12, value=3.5, step=0.1, decimals=1, suffix=" dB")
        interval = RangeSlider(minimum=0, maximum=120, values=(20, 85), suffix=" s")
        opacity = HorizontalSlider()
        opacity.setRange(0, 100)
        opacity.setValue(70)
        for name, field, signal in (
            ("Gain", gain, gain.valueChanged), ("Time window", interval, interval.valuesChanged),
            ("Opacity", opacity, opacity.valueChanged),
        ):
            _field(layout, name, field)
            self._watch(signal, name)
        layout.addWidget(_SignalPreview(gain, interval, opacity))
        layout = _card(page, "Dates, selections and ratings", spacing=9)
        date = DateLineEdit()
        date.setPlaceholderText("Try 2/6/26, 2/6 or 6-2 and press Enter")
        _field(layout, "Date", date)
        self._watch(date.textChanged, "Date")
        self.channels = MultiSelectComboBox(
            items=["Temperature", "Pressure", "Humidity", "Voltage", "Current", "Power", "Frequency"]
        )
        self.channels.setSelectedItems(["Temperature", "Pressure"])
        _field(layout, "Channels", self.channels)
        self._watch(self.channels.selectionChanged, "Channels")
        pills = PillSelector()
        pills.setContentsMargins(0, 0, 0, 0)
        pills.set_pills(["Minimum", "Mean", "Median", "Maximum", "Std. deviation"])
        pills.set_selected_pills(["Mean", "Maximum"])
        _field(layout, "Statistics", pills)
        self._watch(pills.selectionChanged, "Statistics")

        ratings = QtWidgets.QWidget()
        row = QtWidgets.QHBoxLayout(ratings)
        row.setContentsMargins(0, 0, 0, 0)
        clear = ClearButton(tooltip="Clear ratings")
        for rating in (StarRatingWidget(value=3), StarRatingWidget(max_stars=10, value=7)):
            name = f"Rating out of {rating.maximum()}"
            rating.setAccessibleName(name)
            if ratings.focusProxy() is None:
                ratings.setFocusProxy(rating)
            self._watch(rating.valueChanged, name)
            clear.clicked.connect(rating.clear)
            row.addWidget(rating)
            row.addStretch()
        row.addWidget(clear)
        _field(layout, "Ratings", ratings)

    def _formatted_inputs(self, page) -> None:
        page.addWidget(Label("Type a value and press Enter or Tab, or click an example to see its result."))

        def try_example(field: FormattedLineEdit, example: str) -> None:
            field.setText(example)
            field.setFocus()
            field.selectAll()

        groups = (
            ("Numbers and measurements", (
                ("Expression", ExpressionLineEdit(), "Up to 3 decimal places", "100 / 3", "sqrt(144)"),
                ("Quantity", QuantityLineEdit(target_unit="ms"), "Milliseconds", "1.5 s", "250 µs"),
                ("Range list", RangeListLineEdit(), "Integer selections", "1, 3, 7-9", "0:10:2"),
                ("Vector", VectorLineEdit(dimensions=3), "Three coordinates", "(1; 2; 3)", "1.5, 0, -2"),
            )),
            ("Dates and time", (
                ("Date", DateLineEdit(), "DD/MM/YYYY", "2/6/26", "6-2"),
                ("Time", TimeLineEdit(), "HH:MM:SS", "930", "143025"),
                ("Duration", DurationLineEdit(), "Hours, minutes and seconds", "1h30", "90s"),
            )),
        )
        previous = None
        for title, rows in groups:
            layout = _card(page, title)
            grid = QtWidgets.QGridLayout()
            layout.addLayout(grid)
            grid.setColumnStretch(1, 1)
            GallerySpacing(grid, 10)
            for row, (name, field, hint, first, second) in enumerate(rows):
                label = Label(name)
                label.setMinimumWidth(102)
                label.setBuddy(field)
                field.setAccessibleName(name)
                field.setPlaceholderText(hint)
                field.setToolTip(type(field).__name__)
                grid.addWidget(label, row, 0)
                grid.addWidget(field, row, 1)
                if previous is not None:
                    QtWidgets.QWidget.setTabOrder(previous, field)
                previous = field
                self._watch(field.textChanged, name)
                for column, example in enumerate((first, second), 2):
                    button = Button(example, variant="subtle")
                    button.setMinimumWidth(100)
                    button.setAccessibleName(f"Try {example} in {name}")
                    button.clicked.connect(lambda checked, w=field, s=example: try_example(w, s))
                    grid.addWidget(button, row, column)

    def _files(self, page) -> None:
        layout = _card(page, "File and directory paths")
        source = FileLineEdit(text=__file__, extensions=["py", "csv", "h5", "txt"])
        output = FileLineEdit(mode="save", extensions=["csv"], text="measurements.csv")
        folder = DirectoryLineEdit(text=str(Path.home()))
        for name, editor in (("Open file", source), ("Save as", output), ("Folder", folder)):
            _field(layout, name, editor)
            self._watch(editor.textChanged, name)
        layout = _card(page, "Live validation")
        pattern = RegexLineEdit(multi_regex_enabled=True)
        pattern.setText(r"^sensor_\d+$")
        _field(layout, "Pattern", pattern)
        filters = StringFilterLineEdit()
        filters.setText("status==ok; count>=3")
        _field(layout, "Conditions", filters)
        result = _label("", "result")
        result.setWordWrap(True)
        layout.addWidget(result)

        def evaluate():
            match = filters.matches({"status": "ok", "count": 4})
            verdict = "match" if match else "no match"
            if filters.isInvalid():
                verdict = "invalid filter"
            result.setText(f"Sample with status = ok and count = 4   ·   {verdict}")

        filters.filterChanged.connect(evaluate)
        pattern.filterChanged.connect(lambda: self.status.setText("Valid pattern" if pattern.isValid() else "Invalid pattern"))
        self._watch(filters.textChanged, "Conditions")
        evaluate()

        self._regex_assistant(page)

    def _regex_assistant(self, page) -> None:
        layout = _card(page, "ChatGPT Instant · Regex assistant (beta)")
        key = LineEdit()
        key.setAccessibleName("OpenAI API key")
        key.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        key.setClearButtonEnabled(True)
        key.setPlaceholderText(
            "Using OPENAI_API_KEY" if os.getenv("OPENAI_API_KEY", "").strip()
            else "Paste your OpenAI API key for this session"
        )
        key.setToolTip("The key stays in memory. Leave blank to use OPENAI_API_KEY.")
        _field(layout, "API key", key)
        assisted = RegexLineEdit(clear_button=True, assistant=OpenAIRegexAssistant())
        assisted.setText("^sensor_")
        assisted.setSamples(_REGEX_SAMPLES)
        _field(layout, "Pattern", assisted)
        shortcuts = QtWidgets.QWidget()
        examples = HBoxLayout(shortcuts)
        examples.setContentsMargins(0, 0, 0, 0)
        for label, instruction in _REGEX_EXAMPLES.items():
            button = Button(label, variant="subtle")
            button.clicked.connect(lambda checked, text=instruction: assisted.showAssistant(text))
            examples.addWidget(button)
        examples.addStretch()
        _field(layout, "Try a request", shortcuts)

        # A session key is never written to settings or the gallery activity log.
        key.textChanged.connect(lambda text: assisted.setAssistant(OpenAIRegexAssistant(api_key=text.strip() or None)))
        self._watch(assisted.textChanged, "Assisted pattern")

    def _menus(self, page) -> None:
        layout = _card(page, "Combo boxes")
        auto = AutoWidthComboBox()
        auto.addItems(["Elapsed time", "Relative humidity", "Atmospheric pressure"])
        search = self._channel_search()
        search.setCurrentIndex(-1)
        search.lineEdit().setPlaceholderText(f"Search {search.count():,} items by measurement or sensor number")
        history = HistoryComboBox()
        history.set_history(["Last experiment", "Room temperature", "Run 42"])
        history.lineEdit().setPlaceholderText("Enter to submit, Up to recall")
        for name, box in (("Auto width", auto), ("Search", search), ("History", history)):
            _field(layout, name, box)
            self._watch(box.currentTextChanged, name)
        layout = _card(page, "Action buttons")
        actions = QtWidgets.QGridLayout()
        presets = (AddButton, RemoveButton, DuplicateButton, ClearButton, BrowseButton, ConfirmButton, DeleteButton)
        for column, preset in enumerate(presets):
            small = preset()
            small.setObjectName(f"sample{preset.__name__}")
            name = small.toolTip()
            labeled = preset(text=name)
            actions.addWidget(small, 0, column, Qt.AlignmentFlag.AlignHCenter)
            actions.addWidget(labeled, 1, column)
            for button in (small, labeled):
                button.clicked.connect(lambda checked, action=name: self.status.setText(f"{action} clicked"))
        layout.addLayout(actions)
        action_card = layout.parentWidget()

        layout = _card(page, "Menus and toggles")
        row = QtWidgets.QHBoxLayout()
        menu = QtWidgets.QMenu(self)
        for name in ("Measurements", "Settings", "Help"):
            menu.addAction(name).triggered.connect(lambda checked, n=name: self.status.setText(n))
        for button in (IconButton("svg/refresh.svg", tooltip="Refresh"), UpDownButton(), RightLeftButton(),
                       IconMenuButton(menu, tooltip="More actions"), PillButton("Pin selection")):
            row.addWidget(button)
            button.clicked.connect(lambda checked, b=button: self.status.setText(
                (b.toolTip() or b.text()) + ("   ·   Selected" if checked else "")
            ))
        enabled = OnOffButton(text="Enable action buttons", checked=True)
        enabled.setObjectName("actionToggle")
        enabled.toggled.connect(action_card.setEnabled)
        enabled.toggled.connect(
            lambda on: self.status.setText("Action buttons enabled" if on else "Action buttons disabled")
        )
        row.addWidget(enabled)
        row.addStretch()
        layout.addLayout(row)

        heading = QtWidgets.QHBoxLayout()
        heading.addWidget(_label("Toggle height", "cardTitle"))
        heading.addStretch()
        code = _label("OnOffButton()", "toggleCode")
        code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        heading.addWidget(code)
        layout.addLayout(heading)

        sizes = QtWidgets.QGridLayout()
        sizes.setVerticalSpacing(4)
        self.toggle_sizes = QtWidgets.QButtonGroup(self)
        for column, height in enumerate((None, *_SWITCH_HEIGHTS)):
            caption = f"{height} px" if height else "Auto"
            sample = OnOffButton(button_size=height, checked=height is None)
            sample.setAccessibleName(f"Toggle height {caption}")
            sample.setToolTip(f"Preview a {caption} switch" if height else "Use the default height for this spacing mode")
            self.toggle_sizes.addButton(sample, height or 0)
            sizes.setColumnStretch(column, 1)
            sizes.addWidget(sample, 0, column, Qt.AlignmentFlag.AlignCenter)
            sizes.addWidget(_label(caption, "size"), 1, column, Qt.AlignmentFlag.AlignCenter)
        layout.addLayout(sizes)

        def preview_height(height: int) -> None:
            enabled.setSwitchHeight(height or None)
            code.setText(f"OnOffButton(button_size={height})" if height else "OnOffButton()")
            self.status.setText(f"Toggle height   ·   {height} px" if height else "Toggle height   ·   Automatic")

        self.toggle_sizes.idClicked.connect(preview_height)

    def _lists(self, page) -> None:
        settings = _card(page, "Excluded files")
        settings.addWidget(Label("Hide files and folders that match any of these patterns.", variant="caption"))
        patterns = LineEditListWidget(
            items=["**/.svn", "**/.hg", "**/.jj", "**/.DS_Store", "**/Thumbs.db"],
            actions=("edit", "duplicate", "delete"),
        )
        patterns.setObjectName("excludedFiles")
        patterns.setAccessibleName("Excluded file patterns")
        patterns.setFixedHeight(110)
        patterns.setFitToContents(True)
        patterns.valuesChanged.connect(lambda values: self.status.setText("Excluded files   ·   " + ", ".join(values)))
        settings.addWidget(patterns)
        options = HBoxLayout()
        reorder = CheckBox("Allow reordering")
        reorder.toggled.connect(patterns.setReorderable)
        locked = CheckBox("Read only")
        locked.toggled.connect(patterns.setReadOnly)
        locked.toggled.connect(reorder.setDisabled)
        fit = CheckBox("Fit to contents")
        fit.setChecked(True)
        fit.toggled.connect(patterns.setFitToContents)
        for option in (reorder, locked, fit):
            options.addWidget(option)
        options.addStretch()
        settings.addLayout(options)

        strings = EditableStringListWidget()
        for value in ("Baseline", "Warm-up", "Acquisition"):
            strings.addRow(value)
        rows = DynamicRowListWidget(lambda: [
            LineEdit(), _combo(["Temperature", "Pressure", "Voltage"]), SpinBox()
        ])
        rows.from_list([["Probe A", "Temperature", 12], ["Probe B", "Voltage", 8]])
        self._example_lists = (strings, rows)
        _metrics_changed().connect(self._size_example_lists)
        self._size_example_lists()
        for title, widget in (("Reorderable names", strings), ("Mixed editors", rows)):
            layout = _card(page, title)
            layout.addWidget(widget)
            actions = QtWidgets.QHBoxLayout()
            add = AddButton(text="Add row")
            add.clicked.connect(lambda checked, w=widget: w.addRow())
            read = Button("Read values")
            read.clicked.connect(lambda checked, w=widget: self.status.setText(str(w.to_list())))
            actions.addWidget(add)
            actions.addWidget(read)
            actions.addStretch()
            layout.addLayout(actions)

    @QtCore.pyqtSlot()
    def _size_example_lists(self) -> None:
        for widget in self._example_lists:
            # The minimum height includes one full row and the list frame.
            frame = 2 * widget.frameWidth()
            row = widget.minimumSizeHint().height() - frame
            widget.setFixedHeight(3 * row + frame if _density() == "dense" else 135)

    def _plot(self, page, figure, title):
        layout = _card(page, title, 1)
        layout.addWidget(FigureSettingsPanel(figure))
        figure.setMinimumHeight(230)
        figure.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Ignored)
        layout.addWidget(figure, 1)
        actions = QtWidgets.QHBoxLayout()
        for label, fn in (("Fit data", figure.auto_range), ("Restore samples", lambda: self._populate(figure))):
            button = Button(label)
            button.clicked.connect(lambda checked, action=fn: action())
            actions.addWidget(button)
        layout.addLayout(actions)
        self._populate(figure)
        figure.settingsChanged.connect(lambda s: self.status.setText(
            f"{s['mode'].capitalize()}   ·   Line {s['line_width']} px   ·   Marker {s['marker_size']} px"
        ))
        return actions

    def _populate(self, figure) -> None:
        figure.clear_trace()
        figure.clear_regions()
        if isinstance(figure, ScatterFigureWidget):
            for name, phase in (("Morning", 0), ("Evening", 0.8)):
                x = np.linspace(10, 90, 36)
                figure.add_points(x, 20 + 0.4*x + 7*np.sin(x/8 + phase), series_name=name, auto_range=False)
        else:
            x = np.linspace(0, 10, 501)
            figure.add_dataset(np.sin(2*x) * np.exp(-x/12), x=x, name="Signal")
            figure.add_dataset(0.55*np.cos(2*x), x=x, name="Reference")
        figure.auto_range(padding=0.1)

    def _line_chart(self, page) -> None:
        self.line = BaseFigureWidget()
        self.line.set_titles(title="", x="Time (s)", y="Amplitude")
        self.line.line_width = 2
        actions = self._plot(page, self.line, "Signal and reference")
        add = AddButton(text="Add region")
        add.clicked.connect(self.line.toolbar_buttons["add_region"].click)
        actions.addWidget(add)
        actions.addStretch()

    def _scatter_plot(self, page) -> None:
        self.scatter = ScatterFigureWidget()
        self.scatter.marker_size = 9
        self.scatter.set_legend_position("top-left")
        self.scatter.set_titles(title="", x="Time (min)", y="Reading")
        actions = self._plot(page, self.scatter, "Measurements")
        select = CheckBox("Rectangle selection")
        select.toggled.connect(self.scatter.enable_rectangle_selection)
        self.scatter.selectionActiveChanged.connect(select.setChecked)
        actions.addWidget(select)
        actions.addStretch()
        self.scatter.pointsSelected.connect(lambda points: self.status.setText(f"{len(points)} points selected"))
        self.scatter.pointClicked.connect(lambda p: self.status.setText(
            f"{p['series']}   ·   Time {p['x']:.2f} min   ·   Reading {p['y']:.2f}"
        ))


def main() -> int:
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    gallery = WidgetGallery()
    gallery.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
