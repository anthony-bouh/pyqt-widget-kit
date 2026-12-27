"""Opt-in palettes and control sizing for applications using the kit."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from PyQt6 import QtCore, QtGui, QtWidgets

from .resources import _render_stylesheet, resource_path

Theme = Literal["light", "dark", "system"]
Density = Literal["native", "dense", "compact", "comfortable"]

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
class DesignMetrics:
    """Shared logical pixels for a density. Qt scales them for the display."""

    control_height: int = 22
    button_min_width: int = 104
    icon_size: int = 16
    inline_icon_size: int = 12
    border_width: int = 1
    border_radius: int = 4
    spacing: int = 6
    margin: int = 10
    section_spacing: int = 14
    padding: int = 5
    inner_spacing: int = 4

    @property
    def small_icon_size(self) -> int:
        """Base size for indicators, slider handles and stars outside line edits."""
        return self.icon_size - 2

    def height_for(self, widget: QtWidgets.QWidget) -> int:
        """Match the content and padding of one themed row at the widget's font."""
        # QPushButton measures a label. With fractional font metrics this can
        # differ by a pixel from the separately rounded ascent and descent.
        label = widget.fontMetrics().size(QtCore.Qt.TextFlag.TextShowMnemonic, "X")
        return self.control_height + max(0, label.height() - 16)

    @property
    def vertical(self) -> int:
        """Leave 18 pixels for the content. Larger fonts expand the control."""
        return (self.control_height - 18) // 2 - self.border_width


_METRICS = {
    "dense": DesignMetrics(),
    "compact": DesignMetrics(
        control_height=26, border_radius=5, spacing=8, margin=12, section_spacing=16, inner_spacing=5,
        inline_icon_size=14,
    ),
    "comfortable": DesignMetrics(
        control_height=32, border_radius=6, spacing=10, margin=16, section_spacing=20,
        icon_size=18, inline_icon_size=16, padding=9, inner_spacing=8,
    ),
}


class _LayoutNotifier(QtCore.QObject):
    changed = QtCore.pyqtSignal()


def _metrics_changed() -> QtCore.pyqtBoundSignal:
    """Layouts can outlive a theme session, including through restore_theme()."""
    app = QtWidgets.QApplication.instance()
    if not hasattr(app, "_widget_kit_layouts"):
        app._widget_kit_layouts = _LayoutNotifier(app)
    return app._widget_kit_layouts.changed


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


def _density() -> Density | None:
    """Return the active spacing mode, or None when the host controls sizing."""
    session = getattr(QtWidgets.QApplication.instance(), "_widget_kit_theme", None)
    return session.density if session else None


def design_metrics(density: Density | None = None) -> DesignMetrics | None:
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


def _error_color(palette: QtGui.QPalette) -> str:
    session = getattr(QtWidgets.QApplication.instance(), "_widget_kit_theme", None)
    if session and session.error:
        return session.error
    base = palette.base().color()
    if base.alpha() == 0:
        base = QtWidgets.QApplication.palette().base().color()
    return _COLORS["dark" if base.lightness() < 128 else "light"][-1]


def _style_values(
    metrics: DesignMetrics | None = None, palette: QtGui.QPalette | None = None, error: str | None = None,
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
    # Qt adds the base style's spin frame to the editor hint even under QSS.
    # Measure without a widget so an existing theme cannot affect the result.
    spin_extra = 0
    if isinstance(app, QtWidgets.QApplication):
        spin = QtWidgets.QStyleOptionSpinBox()
        spin.frame = True
        content = QtCore.QSize(100, 18)
        extent = app.style().sizeFromContents(QtWidgets.QStyle.ContentsType.CT_SpinBox, spin, content)
        spin_extra = max(0, extent.height() - content.height())
    pill = "border-radius: 0.75em; padding: 0.25em 0.85em;"
    if metrics is not None:
        pill = f"min-height: 16px; border-radius: {m.control_height // 2}px; padding: {m.vertical + 1}px {m.padding + 3}px;"
    elif isinstance(app, QtWidgets.QApplication):
        # Ask the base style for the button chrome, independent of previous QSS.
        height = QtGui.QFontMetrics(app.font()).height()
        size = app.style().sizeFromContents(
            QtWidgets.QStyle.ContentsType.CT_PushButton, QtWidgets.QStyleOptionButton(), QtCore.QSize(100, height)
        )
        extra = max(0, size.height() - height - 2)
        pill = (f"border-radius: {size.height() // 2}px; "
                f"padding: {extra // 2}px 0.85em {extra - extra // 2}px 0.85em;")
    small_icon = m.small_icon_size
    sizes = {
        "border": m.border_width, "radius": m.border_radius, "pad": m.padding, "gap": m.inner_spacing,
        "button_pad": m.vertical + 1, "tool_pad": m.vertical - 1,
        "spin_top": m.vertical - spin_extra // 2, "spin_bottom": m.vertical - (spin_extra + 1) // 2,
        "vertical": m.vertical, "inner": m.control_height - 2 * (m.vertical + m.border_width),
        "small": max(2, m.inner_spacing // 2), "indicator": small_icon - 2, "round": small_icon // 2,
        "handle": small_icon - 4, "overlap": -(small_icon - 4) // 2, "arrow": small_icon + m.inner_spacing,
        "scroll": small_icon - 2, "scroll_radius": (small_icon - 2) // 2,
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


def _native_borders(style: QtWidgets.QStyle, palette: QtGui.QPalette) -> str:
    """Match kit outlines to native controls without changing their size hints."""
    # An existing stylesheet wraps the base style as a child of QStyleSheetStyle.
    if style.objectName() != "fusion" and style.findChild(QtWidgets.QStyle, "fusion") is None:
        return ""

    # Fusion derives button and editor outlines from Window. Its view frames
    # use a lighter shade, while kit borders use Mid.
    border = palette.window().color().darker(140)
    palette.setColor(QtGui.QPalette.ColorRole.Mid, border)
    palette.setColor(QtGui.QPalette.ColorRole.Dark, border)
    panel = QtWidgets.QFrame.Shape.StyledPanel.value
    return (
        f'QAbstractItemView[frameShape="{panel}"], QTextEdit[frameShape="{panel}"], '
        f'QPlainTextEdit[frameShape="{panel}"] {{ border: 1px solid palette(mid); }}'
    )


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
        if self.density == "native":
            rules.append(_native_borders(app.style(), palette))
            # Windows can keep a separate tooltip palette after app.setPalette().
            rules.append("QToolTip { color: palette(text); background: palette(base); border: 1px solid palette(mid); }")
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
    if density is not None and density != "native" and density not in _METRICS:
        raise ValueError("density must be 'native', 'dense', 'compact' or 'comfortable'")
    previous_density = _density()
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
    if previous_density != session.density:
        _metrics_changed().emit()


def restore_theme(app: QtWidgets.QApplication) -> None:
    """Disconnect system updates and restore the palette and QSS from before apply_theme."""
    session = getattr(app, "_widget_kit_theme", None)
    if session is None:
        return
    session.stop_following()
    del app._widget_kit_theme
    _apply_style(app, session.palette, session.sheet)
    _metrics_changed().emit()
