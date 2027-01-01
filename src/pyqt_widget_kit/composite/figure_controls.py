"""Shared settings controls for line and scatter plots."""

from __future__ import annotations

from PyQt6 import QtCore, QtWidgets

from ..controls.combo_boxes import ComboBox
from ..controls.inputs import CheckBox, SpinBox
from ..design.density import _layout_spacing
from ..design.typography import Label
from ..layouts.flow import FlowLayout
from .graph import BaseFigureWidget


class FigureSettingsPanel(QtWidgets.QWidget):
    """Edit a figure live, keeping its toolbar and other panels synchronized."""

    def __init__(
        self, figure: BaseFigureWidget, parent: QtWidgets.QWidget | None = None,
        *, orientation: QtCore.Qt.Orientation = QtCore.Qt.Orientation.Horizontal,
    ) -> None:
        if orientation not in (QtCore.Qt.Orientation.Horizontal, QtCore.Qt.Orientation.Vertical):
            raise ValueError("orientation must be Horizontal or Vertical")
        super().__init__(parent)
        self.figure = figure
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Fixed)
        self.mode_combo = ComboBox()
        for text, value in (("Lines", "lines"), ("Markers", "markers"), ("Both", "lines+markers")):
            self.mode_combo.addItem(text, value)
        self.line_width_spin = SpinBox()
        self.marker_size_spin = SpinBox()
        self.legend_check = CheckBox("Legend")
        self.legend_check.setEnabled(figure.legend is not None)
        self.grid_x_check = CheckBox("Grid X")
        self.grid_y_check = CheckBox("Grid Y")
        self.crosshair_check = CheckBox("Crosshair")
        self._switches = {
            "show_legend": self.legend_check, "show_grid_x": self.grid_x_check,
            "show_grid_y": self.grid_y_check, "crosshair": self.crosshair_check,
        }
        self._sizes = {"line_width": self.line_width_spin, "marker_size": self.marker_size_spin}
        vertical = orientation == QtCore.Qt.Orientation.Vertical
        layout = QtWidgets.QVBoxLayout(self) if vertical else FlowLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for label, field in (
            ("Style", self.mode_combo), ("Line", self.line_width_spin), ("Marker", self.marker_size_spin)
        ):
            pair = QtWidgets.QWidget()
            row = QtWidgets.QHBoxLayout(pair)
            row.setContentsMargins(0, 0, 0, 0)
            caption = Label(label)
            caption.setBuddy(field)
            row.addWidget(caption)
            if vertical:
                row.addStretch()
            field.setAccessibleName(label)
            row.addWidget(field)
            layout.addWidget(pair)
        layout.addWidget(self.legend_check)
        if vertical:
            layout.addWidget(self.grid_x_check)
            layout.addWidget(self.grid_y_check)
        else:
            grid = QtWidgets.QWidget()
            row = QtWidgets.QHBoxLayout(grid)
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(self.grid_x_check)
            row.addWidget(self.grid_y_check)
            layout.addWidget(grid)
        layout.addWidget(self.crosshair_check)
        self._update_spacing()
        for key, switch in self._switches.items():
            switch.toggled.connect(lambda checked, k=key: figure.apply_settings({k: checked}))
        for key, editor in self._sizes.items():
            editor.setRange(1, 100)
            editor.setSuffix(" px")
            editor.valueChanged.connect(lambda value, k=key: figure.apply_settings({k: value}))
        self.mode_combo.currentIndexChanged.connect(
            lambda: figure.apply_settings({"mode": self.mode_combo.currentData()})
        )
        self._sync(figure.current_settings())
        figure.settingsChanged.connect(self._sync)
        figure.destroyed.connect(self._disable)

    def _update_spacing(self) -> None:
        self.layout().setSpacing(_layout_spacing())
        for group in self.findChildren(QtWidgets.QHBoxLayout):
            group.setSpacing(_layout_spacing())

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QtCore.QEvent.Type.StyleChange and self.layout() is not None:
            self._update_spacing()

    def _disable(self) -> None:
        self.setEnabled(False)

    def _sync(self, settings: dict) -> None:
        with QtCore.QSignalBlocker(self.mode_combo):
            self.mode_combo.setCurrentIndex(self.mode_combo.findData(settings["mode"]))
        for key, editor in self._sizes.items():
            with QtCore.QSignalBlocker(editor):
                editor.setMaximum(max(100, settings[key]))
                editor.setValue(settings[key])
        for key, switch in self._switches.items():
            with QtCore.QSignalBlocker(switch):
                switch.setChecked(settings[key])
