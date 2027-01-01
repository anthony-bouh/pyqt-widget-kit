"""Run a small BaseFigureWidget demo."""

from __future__ import annotations

import sys

import numpy as np
from PyQt6 import QtWidgets

from pyqt_widget_kit import (
    BaseFigureWidget, Button, CheckBox, FigureSettingsPanel, FlowLayout, HBoxLayout, Label, VBoxLayout,
    apply_theme, theme_tokens,
)


class BaseFigureDemo(QtWidgets.QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("BaseFigureWidget Demo")

        self.figure = BaseFigureWidget()
        self.figure.set_titles(title="Signal Preview", x="Time (s)", y="Amplitude")
        self.figure.set_legend_position("top-right")
        self.figure.legend.setColumnCount(2)
        self.figure.line_width = 2

        self.settings_panel = FigureSettingsPanel(self.figure)

        self.add_button = Button("Add Curve", variant="primary")
        self.region_button = Button("Add Region")
        self.clear_button = Button("Clear")

        self.styled_button = Button("Styled Curve")
        self.update_button = Button("Update Sine")
        self.visibility_button = Button("Toggle Cosine")
        self.remove_button = Button("Remove Last")
        self.range_button = Button("Focus Range")
        self.auto_range_button = Button("Auto Range")
        self.log_y_check = CheckBox("Log Y")
        self.status_label = Label("Ready", variant="caption")

        controls = HBoxLayout()
        controls.addWidget(self.settings_panel, 1)
        controls.addWidget(self.add_button)
        controls.addWidget(self.region_button)
        controls.addWidget(self.clear_button)

        feature_controls = FlowLayout()
        feature_controls.addWidget(Label("Feature tests", variant="section"))
        feature_controls.addWidget(self.styled_button)
        feature_controls.addWidget(self.update_button)
        feature_controls.addWidget(self.visibility_button)
        feature_controls.addWidget(self.remove_button)
        feature_controls.addWidget(self.range_button)
        feature_controls.addWidget(self.auto_range_button)
        feature_controls.addWidget(self.log_y_check)

        layout = VBoxLayout(self)
        layout.addLayout(controls)
        layout.addLayout(feature_controls)
        layout.addWidget(self.figure)
        layout.addWidget(self.status_label)

        self.add_button.clicked.connect(self._add_curve)
        self.region_button.clicked.connect(self._add_region)
        self.clear_button.clicked.connect(self._clear)
        self.styled_button.clicked.connect(self._add_styled_curve)
        self.update_button.clicked.connect(self._update_sine)
        self.visibility_button.clicked.connect(self._toggle_cosine)
        self.remove_button.clicked.connect(self._remove_last_curve)
        self.range_button.clicked.connect(self._focus_range)
        self.auto_range_button.clicked.connect(self._auto_range)
        self.log_y_check.toggled.connect(self._toggle_log_y)
        self.figure.cursorPositionChanged.connect(self._show_cursor_position)

        self._add_initial_data()
        self.resize(980, 620)

    def _add_initial_data(self) -> None:
        x = np.linspace(0.0, 8.0, 400)
        self.figure.add_dataset(np.sin(2.0 * np.pi * 0.5 * x), x=x, name="Sine")
        self.figure.add_dataset(0.7 * np.cos(2.0 * np.pi * 0.75 * x), x=x, name="Cosine")
        self.figure.add_dataset(np.exp(-x / 5.0) * np.sin(2.0 * np.pi * 1.25 * x), x=x, name="Damped")
        self._set_status("Initial curves loaded")

    def _add_curve(self) -> None:
        x = np.linspace(0.0, 8.0, 400)
        curve_count = len(self.figure.curves) + 1
        y = np.sin(2.0 * np.pi * (0.2 + curve_count * 0.15) * x) / max(1, curve_count / 2)
        curve = self.figure.add_dataset(y, x=x)
        if self.log_y_check.isChecked():
            self.figure.set_curve_visible(curve, False)
        self._set_status(f"Added {curve.name()}")

    def _add_region(self) -> None:
        self.figure.add_vertical_region(2.0, 3.25)
        self._set_status("Added vertical region")

    def _clear(self) -> None:
        self.figure.clear_regions()
        self.figure.clear_trace()
        self.log_y_check.setChecked(False)
        self._set_status("Cleared curves and regions")

    def _add_styled_curve(self) -> None:
        x = np.linspace(0.0, 8.0, 160)
        y = 0.45 * np.sin(2.0 * np.pi * 1.8 * x)
        curve = self.figure.add_dataset(
            y,
            x=x,
            name="Styled",
            color=theme_tokens().accent,
            line_width=3,
            symbol="t",
            marker_size=9,
        )
        if self.log_y_check.isChecked():
            self.figure.set_curve_visible(curve, False)
        self._set_status("Added styled curve")

    def _update_sine(self) -> None:
        if self.figure.get_curve("Sine") is None:
            self._set_status("Sine curve is missing")
            return

        x = np.linspace(0.0, 8.0, 400)
        y = 0.9 * np.sin(2.0 * np.pi * 0.35 * x + 0.6)
        self.figure.update_curve(
            "Sine",
            y=y,
            x=x,
            line_width=3,
            symbol=None,
            visible=True,
        )
        self._set_status("Updated Sine data and style")

    def _toggle_cosine(self) -> None:
        curve = self.figure.get_curve("Cosine")
        if curve is None:
            self._set_status("Cosine curve is missing")
            return

        visible = not curve.isVisible()
        self.figure.set_curve_visible(curve, visible)
        self._set_status(f"Cosine visible: {visible}")

    def _remove_last_curve(self) -> None:
        if not self.figure.curves:
            self._set_status("No curve to remove")
            return

        curve = self.figure.curves[-1]
        name = curve.name() or "last curve"
        self.figure.remove_curve(curve)
        self._set_status(f"Removed {name}")

    def _focus_range(self) -> None:
        self.figure.set_ranges(x=(1.0, 4.0), y=(-1.0, 1.0), padding=0.02)
        self._set_status("Focused x/y range")

    def _auto_range(self) -> None:
        self.figure.auto_range(padding=0.08)
        self._set_status("Auto range applied")

    def _toggle_log_y(self, checked: bool) -> None:
        self.figure.set_log_mode(y=checked)
        if checked and self.figure.get_curve("Log Demo") is None:
            x = np.linspace(1.0, 8.0, 200)
            y = np.exp(x / 2.5)
            self.figure.add_dataset(
                y,
                x=x,
                name="Log Demo",
                line_width=2,
                symbol=None,
            )
        for name in ("Sine", "Cosine", "Damped", "Styled"):
            curve = self.figure.get_curve(name)
            if curve is not None:
                self.figure.set_curve_visible(curve, not checked)
        if checked:
            self.figure.set_curve_visible("Log Demo", True)
        elif self.figure.get_curve("Log Demo") is not None:
            self.figure.set_curve_visible("Log Demo", False)
        self.figure.auto_range(padding=0.08)
        self._set_status(f"Log Y enabled: {checked}")

    def _show_cursor_position(self, x: float, y: float) -> None:
        self.status_label.setText(f"x={x:.3f} y={y:.3f}")

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)


def main() -> int:
    app = QtWidgets.QApplication(sys.argv)
    apply_theme(app, theme="system", density="compact")
    window = BaseFigureDemo()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
