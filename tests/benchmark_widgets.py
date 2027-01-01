"""Run the widget roadmap benchmarks with an editable installation."""

from __future__ import annotations

from statistics import median
from time import perf_counter

from render_gallery import reference_app
from PyQt6 import QtCore, QtWidgets

from pyqt_widget_kit import (
    DynamicRowListWidget, EditableStringListWidget, MultiSelectComboBox, ScatterFigureWidget, apply_theme,
)


def settle() -> None:
    for _ in range(5):
        QtWidgets.QApplication.processEvents()
    QtWidgets.QApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def close(widget: QtWidgets.QWidget) -> None:
    widget.close()
    widget.deleteLater()
    settle()


def elapsed_ms(start: float) -> float:
    settle()
    return (perf_counter() - start) * 1000


def benchmark_selections(count: int) -> None:
    values = [f"Sensor {i:03d}" for i in range(count)]
    box = MultiSelectComboBox(items=values)
    box.resize(320, box.sizeHint().height())
    box.show()
    times = []
    for _ in range(3):
        box.selectAll()
        settle()
        before = dict(box.pills._pills)
        start = perf_counter()
        box.setSelectedItems(values[:-1])
        times.append(elapsed_ms(start))
        assert all(box.pills._pills[label] is before[label] for label in values[:-1])
    print(f"Remove one of {count:3} selections   {median(times):7.2f} ms")
    close(box)


def benchmark_list(kind: str) -> None:
    values = [f"Sample {i:03d}" for i in range(250)]
    data = [[label, i % 100] for i, label in enumerate(values)]
    times = []
    for _ in range(3):
        start = perf_counter()
        if kind == "strings":
            rows = EditableStringListWidget()
            for label in values:
                rows.addRow(label)
        else:
            rows = DynamicRowListWidget(
                lambda: [QtWidgets.QLineEdit(), QtWidgets.QSpinBox()], lazy=kind == "lazy",
            )
            rows.from_list(data)
        rows.resize(320, 150)
        rows.show()
        times.append(elapsed_ms(start))
        widgets = len(rows.findChildren(QtWidgets.QWidget))
        effects = len(rows.findChildren(QtWidgets.QGraphicsOpacityEffect))
        assert rows.to_list() == (values if kind == "strings" else data)
        close(rows)
    print(f"Build and show 250 {kind:7} rows {median(times):7.2f} ms   {widgets} widgets, {effects} effects")


def benchmark_scatter(limit: int | None) -> None:
    times = []
    for _ in range(3):
        figure = ScatterFigureWidget(max_points=limit)
        figure.resize(320, 240)
        figure.set_update_interval(10000)
        figure.add_points(range(1000), range(1000))
        figure.show()
        settle()
        start = perf_counter()
        for i in range(1000, 1100, 10):
            figure.queue_points(range(i, i + 10), range(i, i + 10), auto_range=False)
        figure.flush_points()
        times.append(elapsed_ms(start))
        assert figure.curve_length() == (limit or 1100)
        close(figure)
    print(f"Queue and draw 100 points       {median(times):7.2f} ms   limit {limit or 'off'}")


def main() -> None:
    app = reference_app(require_font=False)
    apply_theme(app, theme="light", density="compact")
    print(f"Qt {QtCore.QT_VERSION_STR}, offscreen Fusion, {app.font().family()}, compact, median of three runs")
    for count in (10, 50, 100, 250):
        benchmark_selections(count)
    for kind in ("strings", "dynamic", "lazy"):
        benchmark_list(kind)
    for limit in (None, 1000):
        benchmark_scatter(limit)


if __name__ == "__main__":
    main()
