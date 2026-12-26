"""Interactive scatter plot widget built on BaseFigureWidget."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Optional, TypedDict

import numpy as np
from PyQt6 import QtCore, QtWidgets
import pyqtgraph as pg

from .graph import BaseFigureWidget, ColorInput, DatasetInput


class ScatterPointPayload(TypedDict, total=False):
    """Payload emitted when a scatter point is clicked or selected."""

    series: str
    index: int
    x: float
    y: float
    metadata: dict[str, object]


class _Highlight(pg.ScatterPlotItem):
    """Keep the original point clickable through its highlight."""

    def mouseClickEvent(self, event) -> None:
        event.ignore()


class ScatterFigureWidget(BaseFigureWidget):
    """
    Interactive scatter figure with per-point metadata and rectangular selection.

    The widget deliberately does not load files or know application-specific
    concepts. Callers provide x/y values and optional metadata dictionaries.
    """

    pointClicked = QtCore.pyqtSignal(dict)
    pointsSelected = QtCore.pyqtSignal(list)

    def __init__(
        self,
        parent: Optional[QtWidgets.QWidget] = None,
        *,
        plot: Optional[pg.PlotWidget] = None,
        with_legend: bool = True,
    ) -> None:
        super().__init__(parent, plot=plot, with_legend=with_legend)

        self.mode = "markers"
        self._scatter_series: list[pg.PlotDataItem] = []
        self._highlight_xy: tuple[float, float] | None = None
        self._selected_xy: list[tuple[float, float]] = []
        self._selection_active = False

        self.highlight = _Highlight(
            size=max(8, self.marker_size + 6),
            pen=pg.mkPen("k", width=2),
            brush=pg.mkBrush(255, 255, 0, 200),
            symbol="o",
        )
        self.highlight.setVisible(False)
        self.highlight.setZValue(5)
        self.plot.addItem(self.highlight, ignoreBounds=True)

        self.multi_highlight = _Highlight(
            size=max(8, self.marker_size + 6),
            pen=pg.mkPen("r", width=2),
            brush=pg.mkBrush(255, 100, 100, 200),
            symbol="o",
        )
        self.multi_highlight.setVisible(False)
        self.multi_highlight.setZValue(4)
        self.plot.addItem(self.multi_highlight, ignoreBounds=True)

        self.selection_roi = pg.RectROI([0, 0], [1, 1], pen=pg.mkPen("g", width=2))
        self.selection_roi.setZValue(10)
        self.selection_roi.addScaleHandle([0, 0], [1, 1])
        self.selection_roi.addScaleHandle([1, 1], [0, 0])

    @property
    def scatter_items(self) -> list[pg.ScatterPlotItem]:
        """Return scatter items in series order."""
        return [series.scatter for series in self._scatter_series]

    @property
    def selection_active(self) -> bool:
        """Whether rectangular point selection is enabled."""
        return self._selection_active

    def series_names(self) -> list[str]:
        """Return scatter series names in display order."""
        return [curve.name() for curve in self._scatter_series]

    def add_points(
        self,
        x: DatasetInput,
        y: DatasetInput,
        *,
        series_name: str = "Series",
        color: Optional[ColorInput] = None,
        metadata: Optional[Sequence[Mapping[str, object] | None]] = None,
        auto_range: bool = True,
    ) -> list[int]:
        """Add points to a named series and return their series-local indices."""
        x_arr = self._to_1d_float_array(x, "x")
        y_arr = self._to_1d_float_array(y, "y")
        if x_arr.shape != y_arr.shape:
            raise ValueError("x and y must have the same shape")
        if x_arr.size == 0:
            return []

        metadata_values = self._normalize_metadata(metadata, x_arr.size)
        name = series_name or self._unused_name("Series")
        curve = next((item for item in self._scatter_series if item.name() == name), None)
        if curve is None:
            curve = self._new_curve(name=name, color=color)
            # PlotDataItem owns the clickable markers. Using the same layer for
            # drawing and picking keeps size, visibility and log transforms aligned.
            curve.scatter.sigClicked.connect(self._on_point_clicked)
            curve.visibleChanged.connect(self._on_visibility_changed)
            self._scatter_series.append(curve)
        elif color is not None:
            self._curve_style(curve)["color"] = color
            self._style_curve(curve)

        start = 0 if curve.xData is None else len(curve.xData)
        count = len(x_arr)
        points = list(curve.opts["data"] or []) if start else []
        points.extend(
            self._point_payload(name, start + i, float(xv), float(yv), meta)
            for i, (xv, yv, meta) in enumerate(zip(x_arr, y_arr, metadata_values))
        )
        if start:
            x_arr = np.concatenate((curve.xData, x_arr))
            y_arr = np.concatenate((curve.yData, y_arr))
        # PlotDataItem clips coordinates independently of its per-point metadata.
        curve.setData(x_arr, y_arr, data=points, clipToView=False)
        if auto_range:
            self.auto_range(padding=0.08)
        return list(range(start, start + count))

    def _set_curve_data(self, curve: pg.PlotDataItem, x: np.ndarray, y: np.ndarray) -> None:
        if curve not in self._scatter_series:
            super()._set_curve_data(curve, x, y)
            return
        previous = curve.opts["data"] or []
        points = [
            self._point_payload(
                curve.name(), i, float(xv), float(yv),
                previous[i]["metadata"] if i < len(previous) else {},
            )
            for i, (xv, yv) in enumerate(zip(x, y))
        ]
        curve.setData(x, y, data=points, clipToView=False)
        self.clear_highlight()

    def clear(self) -> None:
        """Clear scatter series, highlights and selection state."""
        self.clear_trace()

    def clear_trace(self) -> None:
        """The inherited toolbar and the public clear method share this path."""
        self.enable_rectangle_selection(False)
        self.clear_highlight()
        super().clear_trace()

    def _remove_curve_item(self, curve: pg.PlotDataItem) -> None:
        if curve in self._scatter_series:
            self._scatter_series.remove(curve)
            curve.visibleChanged.disconnect(self._on_visibility_changed)
            curve.scatter.sigClicked.disconnect(self._on_point_clicked)
            self.clear_highlight()
        super()._remove_curve_item(curve)

    def _require_series(self, name: str) -> pg.PlotDataItem:
        for curve in self._scatter_series:
            if curve.name() == name:
                return curve
        raise KeyError(name)

    def remove_series(self, series_name: str) -> None:
        """Remove a scatter series by name."""
        self.remove_curve(self._require_series(series_name))

    def set_series_visible(self, series_name: str, visible: bool) -> None:
        """Show or hide one scatter series."""
        self._require_series(series_name).setVisible(bool(visible))

    def _on_visibility_changed(self) -> None:
        self._highlight_xy = None
        self.highlight.hide()
        if self._selection_active:
            self._on_selection_changed()
        else:
            self.clear_multi_selection()

    def clear_highlight(self) -> None:
        """Hide single and multi-point highlights."""
        self._highlight_xy = None
        self.highlight.setData(x=[], y=[])
        self.highlight.hide()
        self.clear_multi_selection()

    def highlight_point(self, x: float, y: float) -> None:
        """Highlight a point in original data units."""
        self._highlight_xy = (float(x), float(y))
        self._draw_highlights(self.highlight, [self._highlight_xy])

    def _draw_highlights(self, layer: pg.ScatterPlotItem, points: list[tuple[float, float]]) -> None:
        coords = np.asarray(points, dtype=float).reshape(-1, 2)
        with np.errstate(divide="ignore", invalid="ignore"):
            if self.log_x:
                coords[:, 0] = np.log10(coords[:, 0])
            if self.log_y:
                coords[:, 1] = np.log10(coords[:, 1])
        valid = coords[np.isfinite(coords).all(axis=1)]
        layer.setData(x=valid[:, 0], y=valid[:, 1])
        layer.setVisible(bool(len(valid)))

    def clear_multi_selection(self) -> None:
        """Clear highlights and notify listeners if a selection was active."""
        if self._selected_xy:
            self._selected_xy = []
            self._draw_highlights(self.multi_highlight, [])
            self.pointsSelected.emit([])

    def _on_log_mode_changed(self) -> None:
        super()._on_log_mode_changed()
        if self._highlight_xy is not None:
            self._draw_highlights(self.highlight, [self._highlight_xy])
        if self._selection_active:
            self._on_selection_changed()
        else:
            self._draw_highlights(self.multi_highlight, self._selected_xy)

    def enable_rectangle_selection(self, enabled: bool = True) -> None:
        """Enable or disable a draggable rectangular selection ROI."""
        enabled = bool(enabled)
        if enabled == self._selection_active:
            return

        if enabled:
            self.clear_highlight()
            self.plot.addItem(self.selection_roi, ignoreBounds=True)
            self._center_selection_roi()
            self.selection_roi.sigRegionChangeFinished.connect(self._on_selection_changed)
            self._selection_active = True
            self._on_selection_changed()
        else:
            if self.selection_roi in self.plot.items():
                self.plot.removeItem(self.selection_roi)
            try:
                self.selection_roi.sigRegionChangeFinished.disconnect(self._on_selection_changed)
            except TypeError:
                pass
            self._selection_active = False
            self.clear_multi_selection()

    def toggle_rectangle_selection(self) -> None:
        """Toggle rectangular selection mode."""
        self.enable_rectangle_selection(not self._selection_active)

    def points_in_rect(
        self,
        x_min: float,
        x_max: float,
        y_min: float,
        y_max: float,
    ) -> list[ScatterPointPayload]:
        """Return point payloads inside a rectangular data region."""
        if x_min > x_max:
            x_min, x_max = x_max, x_min
        if y_min > y_max:
            y_min, y_max = y_max, y_min

        selected: list[ScatterPointPayload] = []
        for curve in self._scatter_series:
            if not curve.isVisible() or curve.xData is None:
                continue
            x, y = curve.xData, curve.yData
            mask = (
                np.isfinite(x) & np.isfinite(y)
                & (x >= x_min) & (x <= x_max)
                & (y >= y_min) & (y <= y_max)
            )
            if self.log_x:
                mask &= x > 0
            if self.log_y:
                mask &= y > 0
            for idx in np.flatnonzero(mask):
                meta = curve.opts["data"][idx]["metadata"]
                selected.append(self._point_payload(curve.name(), int(idx), float(x[idx]), float(y[idx]), meta))
        return selected

    def select_points_in_rect(
        self,
        x_min: float,
        x_max: float,
        y_min: float,
        y_max: float,
        *,
        emit: bool = True,
    ) -> list[ScatterPointPayload]:
        """Highlight and optionally emit points inside a rectangular data region."""
        selected = self.points_in_rect(x_min, x_max, y_min, y_max)
        self._selected_xy = [(point["x"], point["y"]) for point in selected]
        self._draw_highlights(self.multi_highlight, self._selected_xy)
        if emit:
            self.pointsSelected.emit(selected)
        return selected

    def apply_settings(self, settings: Mapping[str, object]) -> None:
        """Apply visual settings to the markers and selection highlights."""
        super().apply_settings(settings)
        for curve in self._scatter_series:
            if curve.opts["symbol"] is None:
                curve.scatter.setSize(self.marker_size)
        highlight_size = max(8, self.marker_size + 6)
        self.highlight.setSize(highlight_size)
        self.multi_highlight.setSize(highlight_size)

    def _on_point_clicked(self, scatter: pg.ScatterPlotItem, points: Sequence[object]) -> None:
        if points is None or len(points) == 0:
            return

        point = points[0]
        point_data = point.data()
        if not isinstance(point_data, dict):
            return
        # A series may have been renamed since its data was loaded.
        payload = self._point_payload(
            scatter.parentItem().name(), point_data["index"], point_data["x"],
            point_data["y"], point_data["metadata"],
        )
        self.highlight_point(payload["x"], payload["y"])
        self.pointClicked.emit(payload)

    def _on_selection_changed(self) -> None:
        if not self._selection_active:
            return

        pos = self.selection_roi.pos()
        size = self.selection_roi.size()
        xs = np.array([pos.x(), pos.x() + size.x()])
        ys = np.array([pos.y(), pos.y() + size.y()])
        # ROI coordinates are view-space exponents on logarithmic axes.
        with np.errstate(over="ignore"):
            if self.log_x:
                xs = np.power(10.0, xs)
            if self.log_y:
                ys = np.power(10.0, ys)
        self.select_points_in_rect(*xs, *ys)

    def _center_selection_roi(self) -> None:
        view_range = self.plot.viewRange()
        x_min, x_max = view_range[0]
        y_min, y_max = view_range[1]
        x_width = (x_max - x_min) / 4
        y_height = (y_max - y_min) / 4
        self.selection_roi.setPos(
            [
                x_min + (x_max - x_min - x_width) / 2,
                y_min + (y_max - y_min - y_height) / 2,
            ]
        )
        self.selection_roi.setSize([x_width, y_height])

    @staticmethod
    def _normalize_metadata(
        metadata: Optional[Sequence[Mapping[str, object] | None]],
        count: int,
    ) -> list[dict[str, object]]:
        if metadata is None:
            return [{} for _ in range(count)]
        if len(metadata) != count:
            raise ValueError("metadata must have the same length as x and y")
        return [dict(item or {}) for item in metadata]

    @staticmethod
    def _point_payload(
        series: str,
        index: int,
        x: float,
        y: float,
        metadata: Mapping[str, object],
    ) -> ScatterPointPayload:
        payload: ScatterPointPayload = {
            **metadata,
            "series": series,
            "index": index,
            "x": x,
            "y": y,
            "metadata": dict(metadata),
        }
        return payload
