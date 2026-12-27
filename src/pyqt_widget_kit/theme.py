"""Opt-in palettes and control sizing for applications using the kit."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from PyQt6 import QtCore, QtGui, QtWidgets

from .resources import _render_stylesheet, resource_path

Theme = Literal["light", "dark", "system"]
Density = Literal["native", "compact", "comfortable"]

# Shared dimensions in logical pixels. Native icons can be smaller than the cap.
ICON_INSET = 3  # One pixel for the outline and two clear pixels each side.
DEFAULT_ICON_BUTTON_SIZE = 22
INLINE_MARGIN = 3
INLINE_SPACING = 2
ROW_PADDING = 3
ROW_ACTION_SIZE = 20
ROW_HANDLE_SIZE = 18
ROW_HANDLE_ICON = 10
TOOLBAR_BUTTON_SIZE = 24
TOOLBAR_MARGIN = 4
TOOLBAR_GAP = 3
PILL_MARGIN = 6


_APPLICATION_SHEETS = (
    "controls.qss", "buttons.qss", "containers.qss", "views.qss",
    "menus.qss", "scrollbars.qss", "widgets.qss",
)


@dataclass(frozen=True)
class _Metrics:
    height: int
    radius: int
    padding: int
    icon: int
    gap: int
    border: int = 1

    @property
    def vertical(self) -> int:
        return (self.height - 18) // 2 - self.border


_METRICS = {
    "comfortable": _Metrics(height=32, radius=6, padding=9, icon=16, gap=8),
    "compact": _Metrics(height=26, radius=5, padding=5, icon=14, gap=5),
}

# Window, surface, alternate surface, controls, text, muted, border, accent, error.
_COLORS = {
    "light": ("#f3f5f8", "#ffffff", "#eef2f6", "#f0f3f7", "#182634", "#5a6a7c", "#cbd4df", "#086c66", "#b42335"),
    "dark": ("#141b25", "#1d2735", "#263447", "#2a384a", "#edf3fb", "#afbed1", "#42546a", "#61d5bf", "#ff8e9b"),
}


def _color(value: str) -> QtGui.QColor:
    color = QtGui.QColor(value)
    if not color.isValid():
        raise ValueError(f"Unknown color {value!r}")
    return color


def _foreground(color: QtGui.QColor) -> str:
    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    luminance = sum(weight * linear(channel) for weight, channel in zip(
        (0.2126, 0.7152, 0.0722), color.getRgbF()[:3]
    ))
    return "#101820" if luminance > 0.2 else "#ffffff"


def _metrics() -> _Metrics | None:
    session = getattr(QtWidgets.QApplication.instance(), "_widget_kit_theme", None)
    return _METRICS.get(session.density) if session else None


def _layout_spacing() -> int:
    """Let the host style supply native layout spacing."""
    metrics = _metrics()
    return metrics.gap if metrics else -1


def _icon_size(widget: QtWidgets.QWidget) -> int:
    metrics = _metrics()
    if metrics:
        return metrics.icon
    return widget.style().pixelMetric(QtWidgets.QStyle.PixelMetric.PM_SmallIconSize, None, widget)


def _error_color(palette: QtGui.QPalette) -> str:
    session = getattr(QtWidgets.QApplication.instance(), "_widget_kit_theme", None)
    if session and session.error:
        return session.error
    base = palette.base().color()
    if base.alpha() == 0:
        base = QtWidgets.QApplication.palette().base().color()
    return _COLORS["dark" if base.lightness() < 128 else "light"][-1]


def _style_values(
    metrics: _Metrics | None = None, palette: QtGui.QPalette | None = None, error: str | None = None,
) -> dict[str, str]:
    """Resolve the same dimensions for named sheets and the full theme."""
    m = metrics or _METRICS["comfortable"]
    app = QtWidgets.QApplication.instance()
    if palette is None:
        palette = app.palette() if isinstance(app, QtWidgets.QApplication) else _palette("light", None)
    highlight = palette.highlight().color()
    checked = highlight if _foreground(highlight) == "#ffffff" else highlight.darker(175)
    # The progress label spans both the filled and empty parts of the track.
    # Blend toward the base so the same foreground is legible on both.
    base = palette.base().color()
    progress = QtGui.QColor.fromRgbF(*(
        0.4 * accent + 0.6 * surface for accent, surface in zip(highlight.getRgbF(), base.getRgbF())
    ))
    pill = "border-radius: 0.75em; padding: 0.25em 0.85em;"
    if metrics is not None:
        pill = f"min-height: 18px; border-radius: {m.height // 2}px; padding: {m.vertical}px {m.padding + 3}px;"
    elif isinstance(app, QtWidgets.QApplication):
        # Ask the base style for the button chrome, independent of previous QSS.
        height = QtGui.QFontMetrics(app.font()).height()
        size = app.style().sizeFromContents(
            QtWidgets.QStyle.ContentsType.CT_PushButton, QtWidgets.QStyleOptionButton(), QtCore.QSize(100, height)
        )
        extra = max(0, size.height() - height - 2)
        pill = (f"border-radius: {size.height() // 2}px; "
                f"padding: {extra // 2}px 0.85em {extra - extra // 2}px 0.85em;")
    sizes = {
        "border": m.border, "radius": m.radius, "pad": m.padding, "gap": m.gap,
        "vertical": m.vertical, "inner": m.height - 2 * (m.vertical + m.border),
        "small": max(2, m.gap // 2), "indicator": m.icon - 2, "round": m.icon // 2,
        "handle": m.icon - 4, "overlap": -(m.icon - 4) // 2, "arrow": m.icon + m.gap,
        "scroll": m.icon - 2, "scroll_radius": (m.icon - 2) // 2,
    }
    return {
        **{key: f"{value}px" for key, value in sizes.items()},
        "icons": Path(resource_path("svg/check.svg")).resolve().parent.as_posix(),
        "pill": pill, "checked": checked.name(), "error": error or _error_color(palette),
        "muted": palette.placeholderText().color().name(), "progress": progress.name(),
    }


def _palette(theme: str, accent: str | None) -> QtGui.QPalette:
    window, base, alternate, button, text, muted, border, default_accent, _ = _COLORS[theme]
    highlight = _color(accent or default_accent)
    palette = QtGui.QPalette()
    role = QtGui.QPalette.ColorRole
    for name, value in {
        role.Window: window, role.Base: base, role.AlternateBase: alternate, role.Button: button,
        role.Text: text, role.WindowText: text, role.ButtonText: text, role.PlaceholderText: muted,
        role.Highlight: highlight.name(), role.HighlightedText: _foreground(highlight),
        role.Mid: border, role.Midlight: alternate, role.Light: base, role.Dark: border,
        role.Link: highlight.name(), role.ToolTipBase: base, role.ToolTipText: text,
    }.items():
        palette.setColor(name, QtGui.QColor(value))
    disabled = QtGui.QPalette.ColorGroup.Disabled
    for name in (role.Text, role.ButtonText, role.WindowText, role.Highlight):
        palette.setColor(disabled, name, QtGui.QColor(muted))
    return palette


def _scheme_name(scheme: QtCore.Qt.ColorScheme) -> str:
    return "dark" if scheme == QtCore.Qt.ColorScheme.Dark else "light"


def _apply_style(app: QtWidgets.QApplication, palette: QtGui.QPalette, sheet: str) -> None:
    # Qt walks the widget tree and calls Python event handlers during restyling.
    # Keep Python-owned windows alive so cyclic GC cannot delete a tree mid-walk.
    windows = app.topLevelWidgets()
    app.setPalette(palette)
    app.setStyleSheet(sheet)
    del windows


class _ThemeSession:
    """One host snapshot and at most one system subscription per application."""

    def __init__(self, app: QtWidgets.QApplication) -> None:
        self.palette = app.palette()
        self.sheet = app.styleSheet()
        self.density: Density = "comfortable"
        self.accent: str | None = None
        self.error: str | None = None
        self.extra_qss = ""
        self.connection: QtCore.QMetaObject.Connection | None = None

    def stop_following(self) -> None:
        if self.connection is not None:
            QtCore.QObject.disconnect(self.connection)
            self.connection = None

    def follow_system(self, app: QtWidgets.QApplication) -> None:
        hints = app.styleHints()
        if self.connection is None:
            self.connection = hints.colorSchemeChanged.connect(self._scheme_changed)
        self.render(app, _scheme_name(hints.colorScheme()))

    def _scheme_changed(self, scheme: QtCore.Qt.ColorScheme) -> None:
        if self.connection is not None:
            self.render(QtWidgets.QApplication.instance(), _scheme_name(scheme))

    def render(self, app: QtWidgets.QApplication, mode: str) -> None:
        palette = _palette(mode, self.accent)
        values = _style_values(_METRICS.get(self.density), palette, self.error or _COLORS[mode][-1])
        sheets = ("widgets.qss",) if self.density == "native" else _APPLICATION_SHEETS
        rules = [_render_stylesheet(name, values) for name in sheets]
        if self.extra_qss:
            rules.append(self.extra_qss)
        _apply_style(app, palette, "\n\n".join(rules))


class _Keep:
    """An omitted color inherits the previous override. None clears it."""


_KEEP = _Keep()


def apply_theme(
    app: QtWidgets.QApplication, theme: Theme = "light", *, density: Density | None = None,
    accent: str | None | _Keep = _KEEP, error: str | None | _Keep = _KEEP, extra_qss: str | None = None,
) -> None:
    """Style open and future widgets. System mode follows Qt and defaults to light.

    The first call uses comfortable spacing and the selected theme's colors.
    Further calls keep omitted options. Pass None for a default color and an
    empty string to remove extra QSS. Use restore_theme to return to the host.
    """
    if theme not in ("light", "dark", "system"):
        raise ValueError("theme must be 'light', 'dark' or 'system'")
    if density is not None and density not in ("native", "compact", "comfortable"):
        raise ValueError("density must be 'native', 'compact' or 'comfortable'")
    session = getattr(app, "_widget_kit_theme", None) or _ThemeSession(app)
    # Validate both colors before changing the current subscription or palette.
    accent_color = session.accent if isinstance(accent, _Keep) else (_color(accent).name() if accent else None)
    error_color = session.error if isinstance(error, _Keep) else (_color(error).name() if error else None)
    session.accent, session.error = accent_color, error_color
    session.density = density or session.density
    if extra_qss is not None:
        session.extra_qss = extra_qss
    app._widget_kit_theme = session
    if theme == "system":
        session.follow_system(app)
    else:
        session.stop_following()
        session.render(app, theme)


def restore_theme(app: QtWidgets.QApplication) -> None:
    """Disconnect system updates and restore the palette and QSS from before apply_theme."""
    session = getattr(app, "_widget_kit_theme", None)
    if session is None:
        return
    session.stop_following()
    del app._widget_kit_theme
    _apply_style(app, session.palette, session.sheet)
