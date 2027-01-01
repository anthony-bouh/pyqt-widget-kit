"""Theme palettes and named accents with separate light and dark shades."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, get_args

from PyQt6 import QtGui, QtWidgets

Theme = Literal["system", "dark", "light"]
THEMES: tuple[Theme, ...] = get_args(Theme)
Accent = Literal["teal", "blue", "plum"]


@dataclass(frozen=True)
class _Colors:
    window: str
    base: str
    alternate: str
    button: str
    text: str
    muted: str
    border: str
    error: str


_COLORS = {
    "light": _Colors("#f3f5f8", "#ffffff", "#eef2f6", "#f0f3f7", "#182634", "#5a6a7c", "#cbd4df", "#b42335"),
    "dark": _Colors("#141b25", "#1d2735", "#263447", "#2a384a", "#edf3fb", "#afbed1", "#42546a", "#ff8e9b"),
}

_ACCENTS: dict[Accent, dict[str, str]] = {
    "teal": {"light": "#086c66", "dark": "#61d5bf"},
    "blue": {"light": "#215fc4", "dark": "#84b7ff"},
    "plum": {"light": "#8144ae", "dark": "#d9a8ff"},
}
ACCENTS: tuple[Accent, ...] = tuple(_ACCENTS)
DEFAULT_ACCENT: Accent = "teal"


def accent_color(accent: Accent | str | None, mode: Literal["light", "dark"]) -> str:
    """Resolve a preset for a concrete scheme, or normalize a custom Qt color."""
    if mode not in _COLORS:
        raise ValueError(f"Expected a light or dark color scheme, got {mode!r}")
    key = DEFAULT_ACCENT if accent is None else accent
    return _ACCENTS[key][mode] if key in _ACCENTS else _color(key).name()


def _color(value: str) -> QtGui.QColor:
    if not isinstance(value, str):
        raise TypeError("Color must be a string")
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


def _error_color(palette: QtGui.QPalette) -> str:
    session = getattr(QtWidgets.QApplication.instance(), "_widget_kit_theme", None)
    if session and session.error:
        return session.error
    base = palette.base().color()
    if base.alpha() == 0:
        base = QtWidgets.QApplication.palette().base().color()
    return _COLORS["dark" if base.lightness() < 128 else "light"].error


def _palette(theme: Literal["light", "dark"], accent: str | None) -> QtGui.QPalette:
    colors = _COLORS[theme]
    highlight = accent_color(accent, theme)
    palette = QtGui.QPalette()
    role = QtGui.QPalette.ColorRole
    for name, value in {
        role.Window: colors.window, role.Base: colors.base, role.AlternateBase: colors.alternate,
        role.Button: colors.button, role.Text: colors.text, role.WindowText: colors.text,
        role.ButtonText: colors.text, role.PlaceholderText: colors.muted, role.Highlight: highlight,
        role.HighlightedText: _foreground(_color(highlight)), role.Mid: colors.border,
        role.Midlight: colors.alternate, role.Light: colors.base, role.Dark: colors.border,
        role.Link: highlight, role.ToolTipBase: colors.base, role.ToolTipText: colors.text,
    }.items():
        palette.setColor(name, QtGui.QColor(value))
    disabled = QtGui.QPalette.ColorGroup.Disabled
    for name in (role.Text, role.ButtonText, role.WindowText, role.Highlight):
        palette.setColor(disabled, name, QtGui.QColor(colors.muted))
    return palette
