"""Run a small PillSelector demo."""

from __future__ import annotations

import sys

from PyQt6 import QtWidgets

from pyqt_widget_kit import PillSelector, apply_theme


def main() -> int:
    app = QtWidgets.QApplication(sys.argv)
    apply_theme(app, theme="system")
    selector = PillSelector()
    selector.setWindowTitle("Pill Selector Demo")
    selector.set_pills(["Python", "Qt", "PyQt6", "Settings", "Widgets"])
    selector.set_selection_mode("multi")
    selector.set_selected_pills(["PyQt6"])
    selector.selectionChanged.connect(print)
    selector.resize(360, 120)
    selector.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
