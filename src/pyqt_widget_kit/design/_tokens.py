"""Shared palette and spacing values for custom painting and QSS."""
from __future__ import annotations

from dataclasses import dataclass

from PyQt6 import QtGui

from .colors import _error_color, _foreground
from .metrics import DesignMetrics


@dataclass(frozen=True, slots=True, kw_only=True)
class ThemeTokens:
    """Resolved QSS strings. Use QColor for colors and design_metrics() for pixel arithmetic.

    The border, radius, pad and gap fields include the px suffix. The outline
    color is border_color. Read a fresh snapshot after a theme change.
    """

    border: str
    radius: str
    pad: str
    gap: str
    window: str
    base: str
    alternate: str
    button: str
    text: str
    window_text: str
    button_text: str
    muted: str
    border_color: str
    accent: str
    highlighted_text: str
    error: str
    checked: str
    progress: str


def _resolve_tokens(palette: QtGui.QPalette, metrics: DesignMetrics) -> ThemeTokens:
    highlight = palette.highlight().color()
    checked = highlight if _foreground(highlight) == "#ffffff" else highlight.darker(175)
    # Blend toward the base so progress text remains legible over the filled
    # and empty parts of the track.
    base = palette.base().color()
    progress = QtGui.QColor.fromRgbF(*(
        0.4 * accent + 0.6 * surface for accent, surface in zip(highlight.getRgbF(), base.getRgbF())
    ))
    return ThemeTokens(
        border=f"{metrics.border_width}px", radius=f"{metrics.border_radius}px",
        pad=f"{metrics.padding}px", gap=f"{metrics.inner_spacing}px",
        window=palette.window().color().name(), base=base.name(),
        alternate=palette.alternateBase().color().name(), button=palette.button().color().name(),
        text=palette.text().color().name(), window_text=palette.windowText().color().name(),
        button_text=palette.buttonText().color().name(), muted=palette.placeholderText().color().name(),
        border_color=palette.mid().color().name(), accent=highlight.name(),
        highlighted_text=palette.highlightedText().color().name(), error=_error_color(palette),
        checked=checked.name(), progress=progress.name(),
    )
