from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import QtWidgets
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtTest import QSignalSpy, QTest

from pyqt_widget_kit.composite.scatter import ScatterFigureWidget


@pytest.fixture(scope="module")
def qapp() -> QtWidgets.QApplication:
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    return app


@pytest.fixture
def figure(qapp: QtWidgets.QApplication) -> ScatterFigureWidget:
    widget = ScatterFigureWidget()
    yield widget
    widget.close()
    widget.deleteLater()


def test_add_points_stores_series_metadata_and_payloads(figure: ScatterFigureWidget) -> None:
    indices = figure.add_points(
        [1.0, 2.0],
        [3.0, 4.0],
        series_name="Batch A",
        metadata=[
            {"file": "a.h5", "filepath": "/data/a.h5"},
            {"file": "b.h5", "filepath": "/data/b.h5"},
        ],
        auto_range=False,
    )

    assert indices == [0, 1]
    assert figure.series_names() == ["Batch A"]
    assert len(figure.curves) == 1
    assert len(figure.scatter_items) == 1

    points = figure.points_in_rect(0.0, 1.5, 0.0, 3.5)
    assert len(points) == 1
    assert points[0]["series"] == "Batch A"
    assert points[0]["index"] == 0
    assert points[0]["metadata"] == {"file": "a.h5", "filepath": "/data/a.h5"}
    assert points[0]["filepath"] == "/data/a.h5"


def test_add_points_appends_to_existing_series(figure: ScatterFigureWidget) -> None:
    figure.add_points([1.0], [2.0], series_name="Series", metadata=[{"id": "first"}], auto_range=False)
    indices = figure.add_points([3.0], [4.0], series_name="Series", metadata=[{"id": "second"}], auto_range=False)

    assert indices == [1]
    assert figure.series_names() == ["Series"]
    assert len(figure.scatter_items[0].points()) == 2

    points = figure.points_in_rect(2.5, 3.5, 3.5, 4.5)
    assert points[0]["index"] == 1
    assert points[0]["id"] == "second"


def test_apply_settings_updates_curve_and_scatter_style(figure: ScatterFigureWidget) -> None:
    figure.add_points([1.0, 2.0], [3.0, 4.0], series_name="Series", auto_range=False)

    figure.apply_settings({"mode": "lines", "line_width": 3, "marker_size": 12})

    curve = figure.curves[0]
    assert curve.opts["pen"] is not None
    assert curve.opts["pen"].width() == 3
    assert curve.opts["symbol"] is None
    assert figure.scatter_items[0].isVisible() is False
    assert figure.scatter_items[0].opts["size"] == 12

    figure.apply_settings({"mode": "markers"})

    assert figure.curves[0].opts["pen"] is None
    assert figure.curves[0].opts["symbol"] == "o"
    assert figure.scatter_items[0].isVisible() is True


def test_point_click_emits_payload_and_highlights_point(figure: ScatterFigureWidget) -> None:
    figure.add_points(
        [1.0],
        [2.0],
        series_name="Series",
        metadata=[{"filepath": "/data/a.h5"}],
        auto_range=False,
    )
    emitted: list[dict] = []
    figure.pointClicked.connect(emitted.append)

    point = figure.scatter_items[0].points()[0]
    figure._on_point_clicked(figure.scatter_items[0], [point])

    assert emitted == [
        {
            "series": "Series",
            "index": 0,
            "x": 1.0,
            "y": 2.0,
            "metadata": {"filepath": "/data/a.h5"},
            "filepath": "/data/a.h5",
        }
    ]
    assert figure.highlight.isVisible() is True


def test_select_points_in_rect_highlights_and_emits(figure: ScatterFigureWidget) -> None:
    figure.add_points([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], series_name="Series", auto_range=False)
    emitted: list[list[dict]] = []
    figure.pointsSelected.connect(emitted.append)

    selected = figure.select_points_in_rect(0.0, 2.5, 0.0, 2.5)

    assert [point["index"] for point in selected] == [0, 1]
    assert [point["index"] for point in emitted[0]] == [0, 1]
    assert figure.multi_highlight.isVisible() is True


def test_clear_removes_series_and_selection_state(figure: ScatterFigureWidget) -> None:
    figure.add_points([1.0], [2.0], series_name="Series", auto_range=False)
    figure.enable_rectangle_selection(True)

    figure.clear()

    assert figure.series_names() == []
    assert figure.curves == []
    assert figure.scatter_items == []
    assert figure.selection_active is False
    assert figure.highlight in figure.plot.items()
    assert figure.multi_highlight in figure.plot.items()


def test_scatter_metadata_cannot_override_point_identity(figure):
    meta = {"x": 999, "y": -3, "index": 45, "series": "wrong", "metadata": 5, "file": "a.h5"}
    figure.add_points([2], [3], metadata=[meta])
    figure.update_curve("Series", name="New")
    expected = {"x": 2, "y": 3, "index": 0, "series": "New", "metadata": meta, "file": "a.h5"}
    assert figure.select_points_in_rect(1, 3, 2, 4) == [expected]
    assert figure.multi_highlight.getData()[0].tolist() == [2]
    clicked = QSignalSpy(figure.pointClicked)
    scatter = figure.scatter_items[0]
    figure._on_point_clicked(scatter, [scatter.points()[0]])
    assert list(clicked) == [[expected]]
    assert figure.highlight.getData()[0].tolist() == [2]


def test_selection_skips_hidden_series_and_reports_empty_results(figure):
    figure.add_points([1, 3], [3, 4], series_name="shown")
    figure.add_points([2], [2], series_name="hidden")
    figure.set_series_visible("hidden", False)
    selected = QSignalSpy(figure.pointsSelected)
    points = figure.select_points_in_rect(0, 5, 0, 5)
    assert [point["series"] for point in points] == ["shown", "shown"]
    assert figure.select_points_in_rect(4, 5, 4, 5) == []
    assert list(selected) == [[points], [[]]]
    assert not figure.multi_highlight.isVisible()
    figure.select_points_in_rect(0, 5, 0, 5, emit=False)
    assert len(selected) == 2
    figure.set_curve_visible("shown", False)
    assert len(selected) == 3 and selected[2] == [[]]


def test_curve_operations_keep_single_marker_layer_and_metadata(figure):
    figure.add_points([1, 2], [5, 8], metadata=[{"id": 0}, {"id": 1}])
    figure.apply_settings({"marker_size": 2})
    curve = figure.require_curve("Series")
    assert figure.curve_length() == 2
    assert curve.scatter is figure.scatter_items[0]
    assert curve.opts["symbolSize"] == curve.scatter.opts["size"] == 2
    figure.update_curve(curve, x=[5, 2], y=[1, 3])
    assert figure.points_in_rect(4, 6, 0, 2)[0]["id"] == 0
    figure.clear_curve(curve)
    assert figure.curve_length() == 0 and not figure.points_in_rect(0, 6, 0, 9)
    assert figure.add_points([5], [6]) == [0]
    figure.remove_curve(curve)
    assert not figure.series_names() and not figure.scatter_items


def test_log_clicks_rectangle_and_toolbar_clear_through_viewport(figure, qapp):
    figure.resize(540, 335)
    figure.show()
    figure.add_points([10, 100, 1000], [1, 2, 3])
    figure.set_log_mode(x=True)
    figure.set_ranges(x=(0, 4), y=(0, 4))
    qapp.processEvents()
    clicked = QSignalSpy(figure.pointClicked)
    selected = QSignalSpy(figure.pointsSelected)
    for _ in range(2):
        # The first paint can resize the axes to fit the platform's tick labels.
        scene_point = figure.plot.getViewBox().mapViewToScene(QPointF(2, 2))
        position = figure.plot.mapFromScene(scene_point)
        QTest.mouseClick(figure.plot.viewport(), Qt.MouseButton.LeftButton, pos=position)
        qapp.processEvents()
    assert [event[0]["x"] for event in clicked] == [100, 100]
    assert figure.highlight.getData()[0].tolist() == [2]

    figure.enable_rectangle_selection()
    figure.selection_roi.setPos([1.5, 1.5])
    figure.selection_roi.setSize([1, 1])
    assert selected[len(selected) - 1][0] == [clicked[0][0]]
    assert figure.multi_highlight.getData()[0].tolist() == [2]
    figure.toolbar_buttons["clear_curves"].click()
    assert selected[len(selected) - 1] == [[]]
    assert not figure.selection_active and figure.selection_roi not in figure.plot.items()
    assert not figure.multi_highlight.isVisible() and not figure.highlight.isVisible()
    assert not figure.series_names() and not figure.scatter_items and not figure.curves
    QTest.mouseClick(figure.plot.viewport(), Qt.MouseButton.LeftButton, pos=position)
    assert len(clicked) == 2


def test_plot_log_mode_updates_existing_highlight_and_crosshair(figure, qapp):
    figure.show()
    figure.add_points([0, 10, 100], [1, 100, 1000])
    figure.highlight_point(10, 100)
    figure.plot.setLogMode(x=True, y=True)
    figure.set_ranges(x=(0, 4), y=(0, 4))
    qapp.processEvents()
    assert figure.log_x and figure.log_y
    assert [(p["x"], p["y"]) for p in figure.points_in_rect(0, 20, 0, 200)] == [(10, 100)]
    x, y = figure.highlight.getData()
    assert x.tolist() == [1] and y.tolist() == [2]
    figure.enable_crosshair()
    positions = QSignalSpy(figure.cursorPositionChanged)
    figure._on_mouse_moved(figure.plot.getViewBox().mapViewToScene(QPointF(1, 2)))
    assert positions[0] == pytest.approx([10, 100])
    figure.set_log_mode()
    x, y = figure.highlight.getData()
    assert x.tolist() == [10] and y.tolist() == [100]


def test_queue_flushes_once_per_series_and_preserves_input_order(figure, monkeypatch):
    updates = []
    fits = []
    append = figure._append_points

    def tracked(x, y, *args):
        updates.append(len(x))
        return append(x, y, *args)

    monkeypatch.setattr(figure, "_append_points", tracked)
    monkeypatch.setattr(figure, "auto_range", lambda **kwargs: fits.append(kwargs))
    for i in range(50):
        figure.queue_points([i], [i], series_name="A", metadata=[{"id": i}])
    figure.queue_points([1], [4], series_name="B")
    assert not updates
    figure.flush_points()
    assert updates == [50, 1] and len(fits) == 1
    assert figure.series_names() == ["A", "B"]
    assert figure.points_in_rect(49, 50, 49, 50)[0]["id"] == 49
    figure.queue_points([50], [11], series_name="A")
    assert figure.add_points([51], [10], series_name="A") == [51]


def test_queued_points_draw_on_timer_and_clear_discards_pending(figure, qapp):
    figure.set_update_interval(0)
    figure.queue_points([5], [6])
    assert figure.curve_length() == 0
    qapp.processEvents()
    assert figure.curve_length() == 1
    figure.queue_points([7], [8])
    figure.queue_points([7], [8], series_name="Other")
    figure.toolbar_buttons["clear_curves"].click()
    qapp.processEvents()
    assert not figure.series_names()
    with pytest.raises(ValueError):
        figure.queue_points([0], [1, 2])
    with pytest.raises(ValueError):
        figure.set_update_interval(-1)
