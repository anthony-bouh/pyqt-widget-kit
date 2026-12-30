"""Side-by-side controls for the gallery's Qt comparison page."""

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import Qt

from ._gallery_layouts import GallerySpacing
from .controls.combo_boxes import HistoryComboBox, SearchableComboBox
from .composite.file_inputs import DirectoryLineEdit, FileLineEdit
from .composite.line_edits import RegexLineEdit, StringFilterLineEdit
from .composite.list_widgets import EditableStringListWidget
from .composite.multi_select import MultiSelectComboBox
from .composite.sliders import FloatSlider, RangeSlider


class ComparisonTabs(QtWidgets.QTabWidget):
    def __init__(self, search: SearchableComboBox) -> None:
        super().__init__()
        self.setAccessibleName("Qt comparison")
        self.addTab(self._pairs(search), "Side by side")
        self.addTab(self._controls(), "Standard controls")
        self.addTab(self._views(), "Views and menus")

    def _pairs(self, search: SearchableComboBox) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        grid = QtWidgets.QGridLayout(page)
        GallerySpacing(grid, (14, 9), (16, 14, 16, 16))
        for column, title in enumerate(("Kit class", "Qt Widgets", "PyQt Widget Kit")):
            heading = QtWidgets.QLabel(title)
            heading.setObjectName("section")
            grid.addWidget(heading, 0, column)
            if column:
                grid.setColumnStretch(column, 1)

        def pair(standard, kit, *, disabled=False):
            name = type(kit).__name__
            label = QtWidgets.QLabel(name)
            label.setBuddy(kit)
            row = grid.rowCount()
            grid.addWidget(label, row, 0)
            for column, field in enumerate((standard, kit), start=1):
                field.setEnabled(not disabled)
                field.setAccessibleName(f"{type(field).__name__} for {name}")
                grid.addWidget(field, row, column)

        self.file = FileLineEdit(mode="save", text="readings.csv", extensions="csv")
        pair(QtWidgets.QLineEdit(self.file.text()), self.file)
        pair(QtWidgets.QLineEdit("Archive"), DirectoryLineEdit(text="Archive"), disabled=True)
        pattern = RegexLineEdit()
        pattern.setText(r"^sample_\d+$")
        pair(QtWidgets.QLineEdit(pattern.text()), pattern)
        self.conditions = StringFilterLineEdit()
        self.conditions.setText("count>=")
        pair(QtWidgets.QLineEdit(self.conditions.text()), self.conditions)

        standard = QtWidgets.QComboBox()
        standard.setModel(search.model())
        standard.setSizeAdjustPolicy(search.sizeAdjustPolicy())
        standard.setMinimumContentsLength(search.minimumContentsLength())
        standard.view().setUniformItemSizes(True)
        pair(standard, search)

        names = ["Temperature", "Pressure", "Voltage"]
        for box in (HistoryComboBox(), MultiSelectComboBox()):
            standard = QtWidgets.QComboBox()
            standard.addItems(names)
            if isinstance(box, MultiSelectComboBox):
                standard.setPlaceholderText("Select items")
                standard.setCurrentIndex(-1)
            if isinstance(box, HistoryComboBox):
                box.set_history(names)
                box.setCurrentIndex(0)
            else:
                box.addItems(names)
            pair(standard, box)

        for slider in (FloatSlider(value=0.65), RangeSlider(values=(25, 75))):
            standard = QtWidgets.QSlider(Qt.Orientation.Horizontal)
            standard.setRange(0, 100)
            standard.setValue(65 if isinstance(slider, FloatSlider) else 25)
            pair(standard, slider)

        items = ["Baseline", "Acquisition"]
        standard = QtWidgets.QListWidget()
        standard.addItems(items)
        standard.setCurrentRow(0)
        editable = EditableStringListWidget()
        # Let the final row absorb spare height instead of stretching the column headings.
        editable.setMaximumHeight(standard.maximumHeight())
        for text in items:
            editable.addRow(text)
        for view in (standard, editable):
            view.setMinimumHeight(92)
            view.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Ignored)
        pair(standard, editable)
        grid.setRowStretch(grid.rowCount() - 1, 1)
        return page

    def _controls(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        GallerySpacing(layout, 14, (16, 16, 16, 16), sections=True)
        group = QtWidgets.QGroupBox("Acquisition settings")
        options = QtWidgets.QGridLayout(group)
        GallerySpacing(options, 12)
        automatic = QtWidgets.QRadioButton("Automatic")
        automatic.setChecked(True)
        record = QtWidgets.QCheckBox("Record samples")
        record.setChecked(True)
        unavailable = QtWidgets.QCheckBox("External trigger")
        unavailable.setEnabled(False)
        options.addWidget(automatic, 0, 0)
        options.addWidget(QtWidgets.QRadioButton("Manual"), 0, 1)
        options.addWidget(record, 0, 2)
        options.addWidget(unavailable, 0, 3)
        date = QtWidgets.QDateEdit(QtCore.QDate(2026, 12, 14))
        date.setCalendarPopup(True)
        time = QtWidgets.QTimeEdit(QtCore.QTime(13, 30))
        start = QtWidgets.QDateTimeEdit(QtCore.QDateTime(date.date(), time.time()))
        for column, editor in enumerate((date, time, start)):
            options.addWidget(editor, 1, column, 1, 2 if column == 2 else 1)
        layout.addWidget(group)
        actions = QtWidgets.QHBoxLayout()
        progress = QtWidgets.QProgressBar()
        step = QtWidgets.QSpinBox()
        step.setRange(0, 100)
        step.valueChanged.connect(progress.setValue)
        step.setValue(64)
        actions.addWidget(step)
        actions.addWidget(progress, 1)
        toggle = QtWidgets.QPushButton("Running")
        toggle.setCheckable(True)
        toggle.setChecked(True)
        toggle.toggled.connect(lambda checked: toggle.setText("Running" if checked else "Paused"))
        actions.addWidget(toggle)
        reset = QtWidgets.QPushButton("Reset")
        reset.clicked.connect(lambda: step.setValue(0))
        actions.addWidget(reset)
        locked = QtWidgets.QPushButton("Export")
        locked.setEnabled(False)
        actions.addWidget(locked)
        layout.addLayout(actions)
        notes = QtWidgets.QTextEdit()
        notes.setHtml("<b>Experiment log</b><p>Probe A is ready for calibration.</p>")
        notes.setAccessibleName("Experiment log")
        raw = QtWidgets.QPlainTextEdit("sample_id, temperature, pressure\n001, 21.3, 101.2\n002, 21.5, 101.3")
        raw.setAccessibleName("Sample values")
        layout.addWidget(notes)
        layout.addWidget(raw)
        return page

    def _views(self) -> QtWidgets.QWidget:
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        menu_bar = QtWidgets.QMenuBar()
        menu_bar.setNativeMenuBar(False)
        view = menu_bar.addMenu("View")
        toolbar = QtWidgets.QToolBar()
        layout.addWidget(menu_bar)
        layout.addWidget(toolbar)
        splitter = QtWidgets.QSplitter()
        tree = QtWidgets.QTreeWidget()
        tree.setHeaderLabel("Sensors")
        for group in ("Chamber A", "Chamber B"):
            item = QtWidgets.QTreeWidgetItem(tree, [group])
            for name in ("Temperature", "Pressure", "Voltage"):
                QtWidgets.QTreeWidgetItem(item, [name])
        tree.expandAll()
        tree.setCurrentItem(tree.topLevelItem(0).child(0))
        table = QtWidgets.QTableWidget(36, 3)
        table.setHorizontalHeaderLabels(["Time", "Temperature", "Pressure"])
        table.setAlternatingRowColors(True)
        table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        for row in range(table.rowCount()):
            for col, value in enumerate((f"13:{row:02}", f"{21 + row / 10:.1f} °C", f"{101 + row / 20:.1f} kPa")):
                table.setItem(row, col, QtWidgets.QTableWidgetItem(value))
        table.selectRow(1)
        splitter.addWidget(tree)
        splitter.addWidget(table)
        splitter.setStretchFactor(1, 2)
        for title, slot in (("Expand all", tree.expandAll), ("Collapse all", tree.collapseAll)):
            action = view.addAction(title)
            action.triggered.connect(slot)
            toolbar.addAction(action)
        view.addSeparator()
        toolbar.addSeparator()
        alternate = view.addAction("Alternating rows")
        alternate.setCheckable(True)
        alternate.setChecked(True)
        alternate.toggled.connect(table.setAlternatingRowColors)
        toolbar.addAction(alternate)
        layout.addWidget(splitter, 1)
        return page
