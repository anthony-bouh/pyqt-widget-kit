# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [6.0.0] - 2027-01-01

### Breaking changes in 6.0

- Import public symbols only from `pyqt_widget_kit`. For example, change
  `from pyqt_widget_kit.controls import Button` to
  `from pyqt_widget_kit import Button`. The design, controls, composite and
  layout packages no longer re-export symbols. Use `from pyqt_widget_kit
  import icons` for the icon namespace. The gallery and checker are module
  commands. Implementation modules and their helpers are private.
- Replace `apply_theme(app, "dark")` with `apply_theme(app, theme="dark")`
  and `design_metrics("dense")` with `design_metrics(density="dense")`.
  Pass all `DesignMetrics` fields by keyword. Use `None` to reset an accent
  or error color. Empty color strings and non-string colors are rejected.
  Supply a string or `None` for `extra_qss`.
- Removed `available_stylesheets`, `load_stylesheet`, `load_stylesheets`,
  `stylesheet_path`, `resource_path` and the public resources module.
  Leave the host appearance alone by omitting `apply_theme`, or opt into
  the application theme and put custom rules in `extra_qss`. Use
  `density="native"` for Qt sizing. The old standalone kit-only stylesheet
  has no public loader. Use `icons.folder()` for bundled art and pass
  custom file paths directly. Icon colors accept strings or `QColor`.
- Widget constructors now have explicit signatures. Keep primary content
  and structural arguments positional. Name configuration options and use
  Qt setters for other properties such as `setPlaceholderText()`. For
  text-first controls, use `LineEdit(parent=host)`, `Label(parent=host)`
  or `AddButton(parent=host)` when omitting text. This applies to formatted
  editors, multiline editors, buttons, switches and checkboxes. `CheckBox`
  is a subclass of `QCheckBox`. Use `isinstance` for Qt type checks.
  `HorizontalSlider` takes only a parent and starts horizontal.
- Change `Button(icon, "Save")` to `Button("Save", icon=icon)`. Pass
  `tooltip=` and `text=` to `IconButton` and `IconMenuButton`. Keep
  `button_size=`, `icon_size=`, `symbolic=` and `variant=` named.
  Explicit dimensions must be positive integers. Replace `switch.connect`
  with `toggled.connect` on `OnOffButton`, `UpDownButton` and
  `RightLeftButton`. Replace `PillButton.set_selected()` and the
  `selected` property with `setChecked()`, `isChecked()` and `:checked`.
- Name `FlowLayout(margin=..., spacing=...)`,
  `SearchableComboBox(max_visible_items=...)`, `RegexLineEdit(multi_regex_enabled=...)`,
  and `FileLineEdit(text=...)` or `DirectoryLineEdit(text=...)`. Use
  `setForcedInvalid(True, reason=message)` on path and regex editors.
  Combo history and visible row limits must be positive integers. Path
  history accepts zero to disable it. Use a boolean for `selection_only`,
  an integer for `empty_index` and integer slider precision. Pass actual
  booleans for configuration flags, including `notify=` on adapter writes.
  Replace `AutoWidthComboBox.on_selection_changed` with a
  `currentIndexChanged` connection. Use `completer().model()` and
  `textActivated` in place of `pFilterModel` and `on_completer_activated`.
- Connect `filterChanged()` on both filter editors and read the updated
  state in the handler. It replaces `regexEnabledChanged`,
  `caseSensitivityChanged`, `multiRegexEnabledChanged`, `enabledChanged`
  and `conditionsChanged`. Mode changes no longer repeat `textChanged`.
  Use `Condition(..., value_pattern=...)`, `RegexSuggestion(pattern,
  explanation=...)` and `OpenAIRegexAssistant(model=..., timeout=...)`.
- Pass insertion positions as `addRow(row=i)` or `addRow(text, row=i)`.
  Give `DynamicRowListWidget` a callable factory. Its rows now use the
  same values as form adapters. Replace combo row indices with labels,
  use booleans for checkable buttons, plain strings for multiline editors
  and lists of labels for pill selections. Combo adapters in the default
  role require string labels. Use `role="data"` for numeric item IDs.
- Name plot options in `set_grid(x=..., y=..., alpha=...)` and
  `set_titles(title=..., x=..., y=...)`. Use `add_dataset(y, x=x)`
  and `update_curve(curve, y=y, x=x)`. Replace `set_legend_visibility(v)`
  with `figure.show_legend = v`, `disable_crosshair()` with
  `enable_crosshair(False)`, `clear_titles()` with `set_titles()` and
  `ScatterFigureWidget.clear()` with `clear_trace()`. Use exact hyphenated
  legend corners such as `"top-left"` and pass a horizontal or vertical
  `Qt.Orientation` to `FigureSettingsPanel`.

### Added

- `API_GROUPS` indexes every root export with selection guidance. Use
  `Accent`, `ButtonSize`, `SwitchSize`, `RowAction` and `ValueRole` for
  typed options. Plot dependencies still load only on demand.
- `theme_tokens()` returns an immutable `ThemeTokens` snapshot shared with
  QSS substitution. Use `style_role()` for custom widgets and read
  [the custom painting example](README.md#custom-widgets) for native sizing.
- `agent_guide_path()` locates the packaged rules and adjacent generated
  catalog. Run `python -m pyqt_widget_kit.check <paths...>` on downstream
  code. Mark intentional exceptions with an inline `# kit: allow-raw`.

## [5.4.0] - 2026-12-30

### Added

- Four new SVG icons bring the catalog to 161. Use `icons.building_shield()`,
  `icons.confirmed_user()`, `icons.mail()` and `icons.result_folder()`.
  Search for them under **Icons** in the gallery to preview sizes and
  colors and copy the Python code.

## [5.3.0] - 2026-12-30

### Added

- Import `icons` from `pyqt_widget_kit` to use all 157 bundled SVGs as
  palette-aware Qt icons. Search the **Icons** gallery page, adjust
  the preview size and color, and copy the Python code.
- `RegexLineEdit` has an opt-in ChatGPT Instant assistant (beta). Use
  `OpenAIRegexAssistant` to generate, edit and explain patterns. Edit the
  draft by hand or ask AI to revise it. Sample matches update locally as
  you type. Only explicit AI requests use the OpenAI API and require a key.
  Try 100 examples under **Files & filters**.
- `ExpressionLineEdit`, `DurationLineEdit`, `QuantityLineEdit`, `RangeListLineEdit`,
  `TimeLineEdit` and `VectorLineEdit` support shorthand keyboard entry.
  Try the examples under **Formatted inputs** in the gallery.
- `FormattedLineEdit` provides shared validation and formatting for these
  editors and `DateLineEdit`. Use `value()` for the parsed Python value
  or keep using `text()` and `value_adapter()` for strings.

### Changed

- The bundled `svg/comment-medical.svg` is now `svg/comment-plus.svg`.
  Use `icons.comment_plus()` for the same artwork.
- Dense layouts now use 4 px between controls and 8 px for margins and
  section gaps. Gallery forms follow these settings. Single-line controls
  keep their 22 px minimum height.

## [5.2.0] - 2026-12-29

### Added

- `DateLineEdit` expands typed or pasted dates to `DD/MM/YYYY` on Enter or
  focus loss without a calendar popup. Both `2/6` and `6-2` mean 2 June of
  the current year. Use `2/6/26` or `2026-06-02` for 2 June 2026. Invalid
  dates stay visible for correction. Try **Date** under **Values & choices**
  in the gallery.

## [5.1.1] - 2026-12-29

### Changed

- The gallery's searchable combo boxes now contain 10,010 choices. Try
  `Frequency` or `0999` in **Menus & buttons** to filter by measurement or sensor.

### Fixed

- `IconMenuButton` now centers its three dots without an overlapping menu
  arrow. Buttons with a text label keep the arrow.
- `SearchableComboBox` suggestions now use the same width, row spacing and
  visible item limit as the dropdown opened with the arrow. Set the limit
  with `max_visible_items` or `setMaxVisibleItems()`.

## [5.1.0] - 2026-12-28

### Added

- `LineEditListWidget` supports settings lists with configurable row actions,
  optional reordering, read-only mode and automatic or fixed height. The
  application controls insertion with `addRow()` and `addAndEditRow()`.
  Use `valuesChanged` or `value_adapter()` to track changes. Try **Excluded
  files** on the gallery's **Editable lists** page.
- Black and color file icons cover 12 more extensions, including `.sqlite`,
  `.sqlite3`, `.db` and `.sql`. `FileLineEdit` selects them automatically.

## [5.0.0] - 2026-12-28

### Breaking changes in 5.0

- The old flat widget modules, including `pyqt_widget_kit.widgets`, have
  been removed. Replace `from pyqt_widget_kit.buttons import Button` with
  `from pyqt_widget_kit import Button`. All 4.1 public names remain available
  at the package root.
- You can also import from `pyqt_widget_kit.design`, `pyqt_widget_kit.controls`,
  `pyqt_widget_kit.composite` and `pyqt_widget_kit.layouts`. For example,
  `Label` moved from `layouts` to `design`.

### Added

- Named Teal, Blue and Plum accents follow system appearance changes.
  Application stylesheets can share the kit's color and spacing tokens.
- Standard text, numeric and combo inputs support validation feedback.
  Spin boxes and combos can leave the mouse wheel to a scrolling form.
- Grid and flow layouts follow density changes. The design guide shows
  measured control heights and the current spacing and accent.

### Changed

- Composite inputs, list actions, graph tools and numeric fields use the
  same controls and sizing profiles as standalone forms.
- `OnOffButton` now defaults to a 16 px track in Dense mode, matching Native.
  Pass `button_size="control"` to keep the track aligned with button height.

### Fixed

- Closing a `MultiSelectComboBox` after clearing its selection could leave
  a pending layout update that crashed Qt when the next widget opened.

## [4.1.0] - 2026-12-27

### Added

- The new `dense` density aligns Qt and kit controls at a 22 px minimum.
  Use `design_metrics()` for shared dimensions and `VBoxLayout`, `HBoxLayout`
  or `FormLayout` for spacing that follows the active profile.
- `Button`, `Label` and `equalize_widths()` provide consistent action variants,
  text roles and button groups. Open **Design guide** in the gallery to
  compare them and see measured control heights.
- The gallery previews toggle heights from 16 to 32 px. Use
  `OnOffButton.setSwitchHeight()` to resize an existing switch.
- File and directory pickers expose their editor, inline actions, host errors
  and optional completion history. Files accept external validation and an
  overwrite confirmation option. Directory paths can be editable.
- `RegexLineEdit` offers an inline Clear action and a single `filterChanged`
  signal. `SearchableComboBox` adds selection-only editing and
  `selectionCommitted` for user choices.
- `value_adapter` reads, writes and observes form values, including combo
  item data, with optional silent writes.
- `IconButton` supports symbolic custom artwork, flat controls and
  `setIconSource()`. See `examples/settings_integration.py` for a working form.

### Changed

- In Dense mode, file pickers and filters use 12 px icons in 18 px buttons.
  The hover outline leaves 2 px of space around each icon.
- Automatic square icon buttons now follow the row height in the sized
  profiles. Pass `button_size=22` for a fixed edge. Native defaults and explicit
  dimensions are unchanged.
- Text buttons, spin boxes and tool buttons share a row height with single-line
  editors. Larger fonts expand the row.
- On/off switches show their state through the thumb position and track
  color. The I/O marks have been removed. Native mode now defaults to a
  16 px track.
- The source archive includes the changelog, runnable examples and test
  setup so the test suite can run from the unpacked release.

### Fixed

- Automatic icon buttons, switches and ratings match Qt button heights
  when the font has fractional pixel measurements.
- In Native mode with Fusion, pills, panels, lists and multiline editors
  now match the border color of standard Qt inputs in both light and dark themes.
- Themed tooltips now follow palette changes on Windows even when Qt uses
  a separate system tooltip palette.

## [4.0.0] - 2026-12-27

### Breaking changes

- The package now ships SVGs in place of the old `ico/` directory. Update
  direct resource paths such as `resource_path("ico/folder.png")` to
  `resource_path("svg/folder.svg")`. Built-in widgets already use the new paths.
- An invalid `StringFilterLineEdit` now matches no records. Clear or disable
  the filter to match all records.
- Pressing Enter in `SearchableComboBox` selects a suggestion. Use
  `HistoryComboBox` for free-text submissions.

### Added

- Added `StarRatingWidget` with five stars by default, a configurable maximum,
  hover previews and keyboard controls.
- Added `OnOffButton` with a sliding white thumb, O/I indicators, an optional
  label and Qt checked-state signals.
- Added `AddButton`, `RemoveButton`, `DeleteButton`, `DuplicateButton`,
  `ClearButton`, `BrowseButton` and `ConfirmButton`. The gallery shows each
  action with and without a text label.
- Added `FileLineEdit`, `FloatSlider`, `RangeSlider`, `MultiSelectComboBox`
  and `FigureSettingsPanel`. Editable rows can restore the new input values.
- Added an interactive gallery with live controls and charts. Run
  `python -m pyqt_widget_kit.gallery` to explore all seven pages, including
  side-by-side comparisons with standard Qt widgets.
- Added light, dark and automatic system themes. Choose comfortable, compact
  or native spacing. Use `extra_qss` for persistent overrides and `restore_theme`
  to return to the original palette and stylesheet.
- Added timed scatter updates via `queue_points` and `flush_points` with an
  optional `max_points` limit per series.
- Both editable lists support Alt+Up and Alt+Down, undo and redo for moves
  and removals, and an Add row action when empty.

### Changed

- Reorderable lists use a neutral minus for removing a row. The red trash
  icon indicates deletion.
- Multi-select fields reuse existing pills and collapse long selections to
  two rows. Pass `max_pill_rows=None` to keep all selections visible.
- Inactive string rows are painted by the delegate. Uniform dynamic lists
  can opt into deferred editors with `lazy=True`.
- File fields reuse SVGs and defer checks while typing. The file icons have
  higher contrast on dark backgrounds.
- Grid settings stay together when the chart panel wraps.
- The default stylesheet loader styles only kit widgets. Themed applications
  can opt into six more sheets for standard controls, views and menus.
- File and filter inputs share Qt's editor geometry. Multi-select fields use
  a native combo box with the searchable popup.
- Combo boxes measure only newly inserted labels. Bulk pill changes avoid
  a full selection scan for each toggle. Plot imports are deferred until needed.
- Widget buttons now use palette-aware SVGs. The package includes icons for
  row duplication, drag handles, chart grids, the crosshair and chart regions.
- Search suggestions activate once. The history combo box uses Up for older
  entries and Down to return to the draft.
- Chart controls support keyboard navigation with Alt+T and an overflow menu
  on narrow figures. Plots use a lighter grid, palette-aware legends and
  distinct styles for the first two traces.
- Inputs and rows follow font sizes. Errors, focus, selected pills and row
  actions have clearer visual feedback.

### Fixed

- Switching themes keeps open windows alive while Qt updates their styles,
  preventing a crash during Python garbage collection.
- Renaming a scatter series keeps its pending points. Bounded series
  preserve sample metadata and remove expired highlights.
- Narrow regex fields keep the caret and validation diamond visible.
- An explicit `row=0` inserts before the first item in both editable lists.
- Flow layouts mirror each line in right-to-left interfaces.
- Chart regions and their limits follow logarithmic axis changes.
- Changing marker size or line width keeps toolbar visibility choices intact.
- Auto-width combo boxes shrink when their widest label is removed or edited.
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

[Unreleased]: https://github.com/anthony-bouh/pyqt-widget-kit/compare/v6.0.0...HEAD
[6.0.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v6.0.0
[5.4.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v5.4.0
[5.3.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v5.3.0
[5.2.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v5.2.0
[5.1.1]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v5.1.1
[5.1.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v5.1.0
[5.0.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v5.0.0
[4.1.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v4.1.0
[4.0.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v4.0.0
[3.0.5]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v3.0.5
[3.0.4]: https://github.com/anthony-bouh/pyqt-widget-kit/commit/56856a1
[3.0.3]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v3.0.3
[3.0.2]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v3.0.2
[3.0.1]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v3.0.1
[3.0.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v3.0.0
[2.0.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v2.0.0
[1.1.0]: https://github.com/anthony-bouh/pyqt-widget-kit/releases/tag/v1.1.0
