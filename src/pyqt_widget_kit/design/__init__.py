"""The shared design system. Importing it never changes the application style."""
from .colors import ACCENTS, DEFAULT_ACCENT, THEMES, Theme, accent_color
from .density import DENSITIES, Density, design_metrics
from .metrics import DesignMetrics
from .typography import Label
from .variants import ButtonVariant, LabelVariant

__all__ = [
    "ACCENTS", "DEFAULT_ACCENT", "DENSITIES", "THEMES", "ButtonVariant", "Density",
    "DesignMetrics", "Label", "LabelVariant", "Theme", "accent_color", "design_metrics",
]
