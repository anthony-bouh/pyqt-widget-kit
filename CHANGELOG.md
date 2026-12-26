# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- Widget buttons now use palette-aware SVGs. The package includes icons for
  row duplication, drag handles, chart grids, the crosshair and chart regions.
- Removed the bundled `ico` directory. Applications referencing its files
  directly need to update their resource paths.
- Invalid filters match no records. Empty and disabled filters match all records.
- Search suggestions activate once. Enter no longer adds free text to the
  searchable combo box. The history combo box uses Up for older entries and
  Down to return to the draft.
- Chart controls support keyboard navigation with Alt+T and an overflow menu
  on narrow figures. Plots use a lighter grid, palette-aware legends and
  distinct styles for the first two traces.
- Inputs and rows follow font sizes. Errors, focus, selected pills and row
  actions have clearer visual feedback.

### Fixed

- Duplicating rows preserves integer spin box values. Failed imports leave
  the current editors intact.
- Regex and filter listeners see the updated validation state. Combined
  patterns, excessive repeat counts and incomplete conditions are validated.
- Single-selection pills respect signal blocking and emit once per change.
  Direction buttons accept a positional parent and show the correct arrow.
- Auto range restores all visible samples, preserves fixed axes and handles
  unordered data. New unnamed traces avoid existing names and colors.
- Scatter clicks, marker sizes, selections and clearing use the same plotted
  points. Log axes preserve original data coordinates, hidden points are
  excluded, and metadata cannot overwrite point identity.

## [3.0.5] - 2026-07-02

### Changed

- Updated the package version to 3.0.5.

## [3.0.4] - 2026-07-02

### Fixed

- Added focus tracking to `DirectoryLineEdit` and adjusted `RegexLineEdit` spacing.

## [3.0.3] - 2026-07-02

### Added

- Plot options now include a chart title. The toolbar follows the lower
  right corner of the plotting area.

## [3.0.2] - 2026-06-30

### Added

- Added a plot-options action to the `BaseFigureWidget` hover toolbar. Its
  dialog configures line/marker display, marker size, line width, and x/y-axis
  titles.

## [3.0.1] - 2026-06-30

### Added

- Added a `BaseFigureWidget` hover-toolbar action that creates a vertical
  selection region centered within the current x-axis range.

## [3.0.0] - 2026-06-16

### Added

- Camera toolbar action for exporting `BaseFigureWidget` charts as PNG files.

### Changed

- Moved figure toolbar and plot-shell Qt styling into the packaged
  `widgets.qss` stylesheet.
- Applied pyqtgraph-specific plot, axis, and legend styling during
  `BaseFigureWidget` initialization.

### Removed

- Removed the public `BaseFigureWidget.set_theme()` placeholder method.

## [2.0.0] - 2026-06-16

### Removed

- Removed the `pyqt_widget_kit.settings` package, its dedicated stylesheet,
  settings-window documentation, and settings-window demo.

## [1.1.0] - 2026-06-12

### Added

- Initial package metadata for `pyqt-widget-kit`.
- Reusable PyQt6 widgets including buttons, combo boxes, line edits, sliders,
  file inputs, list widgets, pill selectors, settings windows, and graph
  helpers.
- Bundled icons and optional QSS stylesheets.
- Settings-window documentation and runnable examples.
- `FigureSettings` typing for `BaseFigureWidget` visual settings.
- `BaseFigureWidget.apply_settings()` for typed, coercion-aware plot settings.
- `ScatterFigureWidget` for interactive scatter plots with per-point metadata,
  click signals, highlights, and rectangular selection.
- Scatter figure demo and focused scatter widget tests.
- GitHub release-note configuration for grouped release announcements.
- Tag-driven GitHub Actions release workflow for `vX.Y.Z` versions.
- README guidance for release notifications, changelog usage, and SemVer.

### Fixed

- GitHub Actions test workflow now installs Qt runtime libraries required for
  PyQt6 imports on Ubuntu runners.

[Unreleased]: https://github.com/anthony-bouh/pyqt-widget-kit/compare/c906532...HEAD
[3.0.5]: https://github.com/anthony-bouh/pyqt-widget-kit/commit/c906532
[3.0.4]: https://github.com/anthony-bouh/pyqt-widget-kit/commit/56856a1
[3.0.3]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v3.0.3
[3.0.2]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v3.0.2
[3.0.1]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v3.0.1
[3.0.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v3.0.0
[2.0.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v2.0.0
[1.1.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v1.1.0
