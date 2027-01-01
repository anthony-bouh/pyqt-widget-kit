"""Density profiles, native sizing and notification of live density changes."""
from __future__ import annotations

from typing import Literal, get_args

from PyQt6 import QtCore, QtWidgets

from .metrics import DesignMetrics

Density = Literal["native", "dense", "compact", "comfortable"]
DENSITIES: tuple[Density, ...] = get_args(Density)

_METRICS = {
    "dense": DesignMetrics(),
    "compact": DesignMetrics(
        control_height=26, border_radius=5, spacing=8, margin=12, section_spacing=16, inner_spacing=5,
        inline_icon_size=14, switch_height=None,
    ),
    "comfortable": DesignMetrics(
        control_height=32, border_radius=6, spacing=10, margin=16, section_spacing=20,
        icon_size=18, inline_icon_size=16, padding=9, inner_spacing=8, switch_height=None,
    ),
}
_QSS_DEFAULTS = _METRICS["comfortable"]


class _LayoutNotifier(QtCore.QObject):
    changed = QtCore.pyqtSignal()


def _metrics_changed() -> QtCore.pyqtBoundSignal:
    """Layouts can outlive a theme session, including through restore_theme()."""
    app = QtWidgets.QApplication.instance()
    if not hasattr(app, "_widget_kit_layouts"):
        app._widget_kit_layouts = _LayoutNotifier(app)
    return app._widget_kit_layouts.changed


def _density() -> Density | None:
    """Return the active spacing mode, or None when the host controls sizing."""
    session = getattr(QtWidgets.QApplication.instance(), "_widget_kit_theme", None)
    return session.density if session else None


def design_metrics(*, density: Density | None = None) -> DesignMetrics | None:
    """Get a named profile or the active one. Host and native sizing use Qt."""
    if density is None:
        density = _density()
    if density is None or density == "native":
        return None
    if density not in _METRICS:
        raise ValueError(f"Unknown density {density!r}")
    return _METRICS[density]


def _layout_spacing() -> int:
    """Let the host style supply native layout spacing."""
    metrics = design_metrics()
    return metrics.inner_spacing if metrics else -1


def _icon_size(widget: QtWidgets.QWidget, *, inline: bool = False) -> int:
    metrics = design_metrics()
    if metrics:
        return metrics.inline_icon_size if inline else metrics.small_icon_size
    return widget.style().pixelMetric(QtWidgets.QStyle.PixelMetric.PM_SmallIconSize, None, widget)
