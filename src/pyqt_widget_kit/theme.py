"""Application-wide style, palette restoration and system color scheme tracking."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from string import Template
from types import EllipsisType
from typing import Literal

from PyQt6 import QtCore, QtGui, QtWidgets

from .design._tokens import ThemeTokens, _resolve_tokens
from .design.colors import ACCENTS, THEMES, Accent, Theme, _color, _palette
from .design.density import DENSITIES, Density, _QSS_DEFAULTS, _density, _metrics_changed, design_metrics
from ._resources import _render_stylesheet, _resource_path


_APPLICATION_SHEETS = (
    "controls.qss", "buttons.qss", "containers.qss", "views.qss",
    "menus.qss", "scrollbars.qss", "widgets.qss",
)


def theme_tokens() -> ThemeTokens:
    """Return the active QSS values, falling back to the host palette outside a theme.

    Before QApplication exists, use the light palette. Native and host sizing
    use comfortable defaults for QSS dimensions and leave design_metrics() unset.
    """
    app = QtWidgets.QApplication.instance()
    session = getattr(app, "_widget_kit_theme", None)
    if session is not None and session.tokens is not None:
        return session.tokens
    palette = app.palette() if isinstance(app, QtWidgets.QApplication) else _palette("light", None)
    return _resolve_tokens(palette, _QSS_DEFAULTS)


def _style_values() -> dict[str, str]:
    """Combine the active tokens with Qt-specific geometry and SVG paths."""
    metrics = design_metrics()
    m = metrics or _QSS_DEFAULTS
    app = QtWidgets.QApplication.instance()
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
        "button_pad": m.vertical + 1, "tool_pad": m.vertical - 1,
        "spin_top": m.vertical - spin_extra // 2, "spin_bottom": m.vertical - (spin_extra + 1) // 2,
        "vertical": m.vertical, "inner": m.control_height - 2 * (m.vertical + m.border_width),
        "small": max(2, m.inner_spacing // 2), "indicator": small_icon - 2, "round": small_icon // 2,
        "handle": small_icon - 4, "overlap": -(small_icon - 4) // 2, "arrow": small_icon + m.inner_spacing,
        "scroll": small_icon - 2, "scroll_radius": (small_icon - 2) // 2,
    }
    return {
        **asdict(theme_tokens()),
        **{key: f"{value}px" for key, value in sizes.items()},
        "icons": Path(_resource_path("svg/check.svg")).resolve().parent.as_posix(),
        "pill": pill,
    }


def _widget_stylesheet() -> str:
    """Preview just the kit widget rules in the gallery's host-style comparison."""
    return _render_stylesheet("widgets.qss", _style_values())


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


def _scheme_name(scheme: QtCore.Qt.ColorScheme) -> Literal["light", "dark"]:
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
        self.tokens: ThemeTokens | None = None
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

    def render(self, app: QtWidgets.QApplication, mode: Literal["light", "dark"]) -> None:
        palette = _palette(mode, self.accent)
        native = self.density == "native"
        # Native styles can change the palette's outline color. Publish the
        # final snapshot before setPalette() delivers widget change events.
        borders = _native_borders(app.style(), palette) if native else ""
        self.tokens = _resolve_tokens(palette, design_metrics() or _QSS_DEFAULTS)
        values = _style_values()
        sheets = ("widgets.qss",) if native else _APPLICATION_SHEETS
        rules = [_render_stylesheet(name, values) for name in sheets]
        if native:
            rules.append(borders)
            # Windows can keep a separate tooltip palette after app.setPalette().
            rules.append("QToolTip { color: palette(text); background: palette(base); border: 1px solid palette(mid); }")
        if self.extra_qss:
            rules.append(Template(self.extra_qss).safe_substitute(values))
        _apply_style(app, palette, "\n\n".join(rules))


def apply_theme(
    app: QtWidgets.QApplication, *, theme: Theme = "light", density: Density | None = None,
    accent: Accent | str | None | EllipsisType = ..., error: str | None | EllipsisType = ...,
    extra_qss: str | None = None,
) -> None:
    """Style open and future widgets. System mode follows Qt and defaults to light.

    The first call uses comfortable spacing and the selected theme's colors.
    Named accents follow the active palette. Hex values stay fixed.
    Further calls keep omitted options. Pass None for a default color and an
    empty string to remove extra QSS. Use restore_theme to return to the host.
    """
    if theme not in THEMES:
        raise ValueError("theme must be 'light', 'dark' or 'system'")
    if density is not None and density not in DENSITIES:
        raise ValueError("density must be 'native', 'dense', 'compact' or 'comfortable'")
    if extra_qss is not None and not isinstance(extra_qss, str):
        raise TypeError("extra_qss must be a string")
    previous_density = _density()
    session = getattr(app, "_widget_kit_theme", None) or _ThemeSession(app)
    # Validate both colors before changing the current subscription or palette.
    # Store preset names so a system scheme change resolves the matching shade.
    selected = session.accent if accent is ... else accent
    if selected is not None and selected not in ACCENTS:
        selected = _color(selected).name()
    error_color = session.error if error is ... else (_color(error).name() if error is not None else None)
    session.accent, session.error = selected, error_color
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
