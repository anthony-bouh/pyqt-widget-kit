"""Property-based selectors for custom widgets."""
from __future__ import annotations

from PyQt6 import QtWidgets


def _repolish(widget: QtWidgets.QWidget) -> None:
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
        widget.update()


def style_role(
    widget: QtWidgets.QWidget, role: str, *, variant: str | None = None, size: str | None = None,
) -> None:
    """Tag a custom widget for extra_qss selectors and refresh its style.

    Match kitRole, kitVariant and kitSize. Omit variant or size to clear it.
    """
    for name, value in (("role", role), ("variant", variant), ("size", size)):
        if value is not None and not isinstance(value, str):
            raise TypeError(f"{name} must be a string")
    widget.setProperty("kitRole", role)
    widget.setProperty("kitVariant", variant)
    widget.setProperty("kitSize", size)
    _repolish(widget)
