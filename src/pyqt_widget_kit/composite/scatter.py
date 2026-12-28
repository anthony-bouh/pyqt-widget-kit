"""Interactive scatter plot widget built on BaseFigureWidget."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Optional, TypedDict

import numpy as np
from PyQt6 import QtCore, QtWidgets
import pyqtgraph as pg

from .graph import BaseFigureWidget, ColorInput, DatasetInput


@dataclass
class _PendingPoints:
    x: deque[np.ndarray] = field(default_factory=deque)
    y: deque[np.ndarray] = field(default_factory=deque)
    metadata: deque[dict[str, object]] = field(default_factory=deque)
    color: ColorInput | None = None
    auto_range: bool = False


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
    Set max_points to retain only the newest samples per series, including
    queued updates. By default, the number of samples is unlimited.
    """

    pointClicked = QtCore.pyqtSignal(dict)
    pointsSelected = QtCore.pyqtSignal(list)
    selectionActiveChanged = QtCore.pyqtSignal(bool)

    def __init__(
        self,
        parent: Optional[QtWidgets.QWidget] = None,
        *,
        plot: Optional[pg.PlotWidget] = None,
        with_legend: bool = True,
        max_points: int | None = None,
    ) -> None:
        if max_points is not None and (type(max_points) is not int or max_points < 1):
            raise ValueError("max_points must be a positive integer or None")
        self._max_points = max_points
        super().__init__(parent, plot=plot, with_legend=with_legend)

        self.mode = "markers"
        self._scatter_series: list[pg.PlotDataItem] = []
        self._pending: dict[str, _PendingPoints] = {}
        self._flush_timer = QtCore.QTimer(self)
        self._flush_timer.setSingleShot(True)
        self._flush_timer.setInterval(33)
        self._flush_timer.timeout.connect(self.flush_points)
        self._highlight_xy: tuple[float, float] | None = None
        self._clicked_point: ScatterPointPayload | None = None
        self._selected_points: list[ScatterPointPayload] = []
        self._selection_active = False

        self.highlight = _Highlight(
            size=max(8, self.marker_size + 6),
            symbol="o",
        )
        self.highlight.setVisible(False)
        self.highlight.setZValue(5)
        self.plot.addItem(self.highlight, ignoreBounds=True)

        self.multi_highlight = _Highlight(
            size=max(8, self.marker_size + 6),
            symbol="o",
        )
        self.multi_highlight.setVisible(False)
        self.multi_highlight.setZValue(4)
        self.plot.addItem(self.multi_highlight, ignoreBounds=True)

        self.selection_roi = pg.RectROI([0, 0], [1, 1])
        self._style_selection()
        self.selection_roi.setZValue(10)
        self.selection_roi.addScaleHandle([0, 0], [1, 1])
        self.selection_roi.addScaleHandle([1, 1], [0, 0])

    def changeEvent(self, event: QtCore.QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QtCore.QEvent.Type.PaletteChange and hasattr(self, "selection_roi"):
            self._style_selection()

    def _style_selection(self) -> None:
        accent = self.palette().highlight().color()
        foreground = self.palette().text().color()
        self.selection_roi.setPen(pg.mkPen(accent, width=2))
        self.highlight.setPen(pg.mkPen(foreground, width=2))
        self.highlight.setBrush(pg.mkBrush(accent))
        self.multi_highlight.setPen(pg.mkPen(accent, width=2))
        accent.setAlpha(100)
        self.multi_highlight.setBrush(pg.mkBrush(accent))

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

    def set_update_interval(self, milliseconds: int) -> None:
        """Set the delay from the first queued sample to the next redraw."""
        if milliseconds < 0:
            raise ValueError("milliseconds must be nonnegative")
        self._flush_timer.setInterval(milliseconds)

    def queue_points(
        self,
        x: DatasetInput,
        y: DatasetInput,
        *,
        series_name: str = "Series",
        color: ColorInput | None = None,
        metadata: Sequence[Mapping[str, object] | None] | None = None,
        auto_range: bool = True,
    ) -> None:
        """Queue a GUI-thread update. Each series redraws once per interval."""
        xs = self._to_1d_float_array(x, "x")
        ys = self._to_1d_float_array(y, "y")
        if xs.shape != ys.shape:
            raise ValueError("x and y must have the same shape")
        if not xs.size:
            return
        meta = self._normalize_metadata(metadata, len(xs))
        name = series_name or self._unused_name("Series")
        batch = self._pending.get(name)
        if batch is None:
            batch = self._pending[name] = _PendingPoints(metadata=deque(maxlen=self._max_points))
        # Bound the waiting batch as well as the data already on screen.
        if self._max_points is not None:
            limit = self._max_points
            xs, ys, meta = xs[-limit:], ys[-limit:], meta[-limit:]
            excess = len(batch.metadata) + len(xs) - limit
            while excess > 0:
                if excess < len(batch.x[0]):
                    batch.x[0] = batch.x[0][excess:]
                    batch.y[0] = batch.y[0][excess:]
                    break
                excess -= len(batch.x.popleft())
                batch.y.popleft()
        batch.x.append(xs.copy())
        batch.y.append(ys.copy())
        batch.metadata.extend(meta)
        if color is not None:
            batch.color = color
        batch.auto_range |= auto_range
        if not self._flush_timer.isActive():
            self._flush_timer.start()

    def flush_points(self) -> None:
        """Draw queued samples immediately, fitting all updated series once."""
        self._flush_timer.stop()
        pending, self._pending = self._pending, {}
        for name, batch in pending.items():
            self._append_points(
                np.concatenate(batch.x), np.concatenate(batch.y),
                name, batch.color, list(batch.metadata),
            )
        if any(batch.auto_range for batch in pending.values()):
            self.auto_range(padding=0.08)
        if pending and self._selection_active:
            self._on_selection_changed()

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
        """Return the indices of newly added points retained in the series."""
        x_arr = self._to_1d_float_array(x, "x")
        y_arr = self._to_1d_float_array(y, "y")
        if x_arr.shape != y_arr.shape:
            raise ValueError("x and y must have the same shape")
        if x_arr.size == 0:
            return []

        metadata_values = self._normalize_metadata(metadata, x_arr.size)
        if self._pending:
            self.flush_points()
        name = series_name or self._unused_name("Series")
        indices = self._append_points(x_arr, y_arr, name, color, metadata_values)
        if auto_range:
            self.auto_range(padding=0.08)
        if self._selection_active:
            self._on_selection_changed()
        return list(indices)

    def _append_points(
        self, x_arr: np.ndarray, y_arr: np.ndarray, name: str,
        color: ColorInput | None, metadata_values: list[dict[str, object]],
    ) -> range:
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

        previous = 0 if curve.xData is None else len(curve.xData)
        start = previous
        if self._max_points is not None:
            limit = self._max_points
            if len(x_arr) > limit:
                x_arr, y_arr = x_arr[-limit:].copy(), y_arr[-limit:].copy()
                metadata_values = metadata_values[-limit:]
            start = min(previous, limit - len(x_arr))
        count = len(x_arr)
        points = curve.opts["data"][-start:] if start else []
        if start < previous:
            for index, point in enumerate(points):
                point["index"] = index
        points.extend(
            self._point_payload(name, start + i, float(xv), float(yv), meta)
            for i, (xv, yv, meta) in enumerate(zip(x_arr, y_arr, metadata_values))
        )
        if start:
            x_arr = np.concatenate((curve.xData[-start:], x_arr))
            y_arr = np.concatenate((curve.yData[-start:], y_arr))
        # PlotDataItem clips coordinates independently of its per-point metadata.
        curve.setData(x_arr, y_arr, data=points, clipToView=False)
        if start < previous:
            self._prune_highlights()
        return range(start, start + count)

    def _prune_highlights(self) -> None:
        """Retain the original samples even when new data repeats their coordinates."""
        if self._highlight_xy is None and (self._selection_active or not self._selected_points):
            return
        data = {c.name(): c.opts["data"] for c in self._scatter_series if c.isVisible()}

        def retained(point: ScatterPointPayload) -> bool:
            series = data.get(point["series"], ())
            index = point["index"]
            return index < len(series) and series[index] is point

        if self._highlight_xy is not None:
            found = retained(self._clicked_point) if self._clicked_point is not None else any(
                (p["x"], p["y"]) == self._highlight_xy for series in data.values() for p in series
            )
            if not found:
                self._highlight_xy = self._clicked_point = None
                self.highlight.hide()
        if self._selected_points and not self._selection_active:
            self._selected_points = [p for p in self._selected_points if retained(p)]
            self._draw_highlights(self.multi_highlight, self._selected_xy)
            self.pointsSelected.emit(self._copy_points(self._selected_points))

    def _rename_curve(self, item: pg.PlotDataItem, name: str) -> None:
        old = item.name()
        if item in self._scatter_series and name != old:
            if name in self._pending or name in self.series_names():
                raise ValueError(f"Series already exists: {name}")
            if old in self._pending:
                self._pending[name] = self._pending.pop(old)
            for point in item.opts["data"] or []:
                point["series"] = name
        super()._rename_curve(item, name)

    def _set_curve_data(self, curve: pg.PlotDataItem, x: np.ndarray, y: np.ndarray) -> None:
        if curve not in self._scatter_series:
            super()._set_curve_data(curve, x, y)
            return
        self._pending.pop(curve.name(), None)
        previous = curve.opts["data"] or []
        if self._max_points is not None and len(x) > self._max_points:
            first = len(x) - self._max_points
            x, y = x[first:].copy(), y[first:].copy()
            previous = previous[first:]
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
        self._flush_timer.stop()
        self._pending.clear()
        self.enable_rectangle_selection(False)
        self.clear_highlight()
        super().clear_trace()

    def _remove_curve_item(self, curve: pg.PlotDataItem) -> None:
        if curve in self._scatter_series:
            self._pending.pop(curve.name(), None)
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
        if self._pending.pop(series_name, None) is not None and series_name not in self.series_names():
            return
        self.remove_curve(self._require_series(series_name))

    def set_series_visible(self, series_name: str, visible: bool) -> None:
        """Show or hide one scatter series."""
        self._require_series(series_name).setVisible(bool(visible))

    def _on_visibility_changed(self) -> None:
        self._highlight_xy = self._clicked_point = None
        self.highlight.hide()
        if self._selection_active:
            self._on_selection_changed()
        else:
            self.clear_multi_selection()

    def clear_highlight(self) -> None:
        """Hide single and multi-point highlights."""
        self._highlight_xy = self._clicked_point = None
        self.highlight.setData(x=[], y=[])
        self.highlight.hide()
        self.clear_multi_selection()

    def highlight_point(self, x: float, y: float) -> None:
        """Highlight a point in original data units."""
        self._clicked_point = None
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
        if self._selected_points:
            self._selected_points = []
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
        self.selectionActiveChanged.emit(self._selection_active)

    def toggle_rectangle_selection(self) -> None:
        """Toggle rectangular selection mode."""
        self.enable_rectangle_selection(not self._selection_active)

    @property
    def _selected_xy(self) -> list[tuple[float, float]]:
        return [(p["x"], p["y"]) for p in self._selected_points]

    @staticmethod
    def _copy_points(points: list[ScatterPointPayload]) -> list[ScatterPointPayload]:
        return [dict(point, metadata=dict(point["metadata"])) for point in points]

    def points_in_rect(
        self, x_min: float, x_max: float, y_min: float, y_max: float,
    ) -> list[ScatterPointPayload]:
        """Return point payloads inside a rectangular data region."""
        return self._copy_points(self._points_in_rect(x_min, x_max, y_min, y_max))

    def _points_in_rect(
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
            selected.extend(curve.opts["data"][idx] for idx in np.flatnonzero(mask))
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
        self._selected_points = self._points_in_rect(x_min, x_max, y_min, y_max)
        selected = self._copy_points(self._selected_points)
        self._draw_highlights(self.multi_highlight, self._selected_xy)
        if emit:
            self.pointsSelected.emit(selected)
        return selected

    def apply_settings(self, settings: Mapping[str, object]) -> None:
        """Apply visual settings to the markers and selection highlights."""
        super().apply_settings(settings)
        if "marker_size" not in settings and "mode" not in settings:
            return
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
        self._clicked_point = point_data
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
