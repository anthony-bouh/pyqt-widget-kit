# PyQt Widget Kit

[![Latest release](https://img.shields.io/github/v/release/anthony-bouh/pyqt-widget-kit?sort=semver)](https://github.com/anthony-bouh/pyqt-widget-kit/releases/latest)
[![Changelog](https://img.shields.io/badge/changelog-Keep%20a%20Changelog-blue)](CHANGELOG.md)

Reusable PyQt6 widgets and graph helpers packaged for installation from GitHub
or as a local editable dependency.

## Install

For local development:

```bash
python -m pip install -e ".[dev]"
```

Install the latest development version from GitHub.

```bash
python -m pip install "git+https://github.com/anthony-bouh/pyqt-widget-kit.git"
```

To install a specific revision, choose a tag from [Releases](https://github.com/anthony-bouh/pyqt-widget-kit/releases).
This example uses `v4.0.0`.

```bash
python -m pip install "git+https://github.com/anthony-bouh/pyqt-widget-kit.git@v4.0.0"
```

Check the version currently installed in the active Python environment:

```bash
python -m pip show pyqt-widget-kit
```

You can also download the wheel or source archive from
[GitHub Releases](https://github.com/anthony-bouh/pyqt-widget-kit/releases/latest).

When upgrading from 3.x, replace direct paths such as `ico/folder.png` with
`svg/folder.svg`. See the [migration notes](CHANGELOG.md#breaking-changes)
for changes to filtering and search.

## Quick Use

After installation, run the interactive gallery to try the controls, switch
the palette and density, and inspect live values.

```bash
python -m pyqt_widget_kit.gallery
```

The following example opens a standalone pill selector.

```python
from PyQt6 import QtWidgets
from pyqt_widget_kit import PillSelector

app = QtWidgets.QApplication([])

selector = PillSelector()
selector.set_pills(["Python", "Qt", "PyQt6", "GUI"])
selector.set_selection_mode("multi")
selector.selectionChanged.connect(print)
selector.show()

app.exec()
```

## Action buttons

Use `AddButton`, `RemoveButton`, `DeleteButton`, `DuplicateButton`,
`ClearButton`, `BrowseButton` or `ConfirmButton` for common actions. Each
inherits from `IconButton` and supports the usual `QPushButton` signals.
See [the buttons and switch](docs/themes/action-buttons.png) or open **Menus &
buttons** in the gallery.

```python
from pyqt_widget_kit import AddButton, DeleteButton, EditableStringListWidget, RemoveButton

rows = EditableStringListWidget()
add = AddButton(text="Add row")
remove = RemoveButton(tooltip="Remove selected row")
delete = DeleteButton(text="Delete file", tooltip="Permanently delete the file")

add.clicked.connect(lambda: rows.addRow())
remove.clicked.connect(lambda: rows.remove(rows.currentItem()))
```

**Remove** uses a neutral minus for taking an item out of a collection.
**Delete** uses a red trash icon for destructive actions. Your application
handles confirmation and deletion in the connected slot. Clicking a standalone
button only emits the usual Qt signals.

Buttons start square with an SVG, a tooltip and an accessible name.
Pass `text=` or call `setText()` to show a label. Clearing the label restores
the square shape. Use `button_size` for the icon-only edge length, `icon_size`
for the artwork size, and `icon` for a custom path or `QIcon`. For example,
`BrowseButton(icon="svg/folder.svg", tooltip="Choose a directory")` uses the
closed folder icon.

### On/off toggle

![Off and on switches](docs/themes/on-off.png)

`OnOffButton()` starts off with a gray track and an **O**. When you turn it
on, the white thumb slides across, the track takes the theme accent color,
and an **I** appears. Use `checked=True` to start on and `text` for a
clickable label beside the track.

```python
from pyqt_widget_kit import OnOffButton

standalone = OnOffButton()
updates = OnOffButton(text="Live updates", checked=True)
updates.toggled.connect(lambda on: print("Updates enabled" if on else "Updates paused"))
updates.setChecked(False)
```

Read the state with `isChecked()` or flip it with `toggle()`. Clicking or
pressing Space flips the switch. The `switch(bool)` signal mirrors `toggled(bool)`
for consistency with `UpDownButton` and `RightLeftButton`. Connect to one of
these signals to handle each change once.

The track matches the height of a standard push button in each spacing mode
and mirrors in right-to-left layouts. Use `button_size` to override the track
height. Pass a custom `icon` if you prefer a checkable icon button.

## Inputs and editable lists

Create these widgets after constructing a `QApplication`.

```python
from pyqt_widget_kit import FileLineEdit, FloatSlider, MultiSelectComboBox, RangeSlider

source = FileLineEdit(mode="open", extensions=["csv", "h5"])
output = FileLineEdit(mode="save", extensions=["csv"])
source.validityChanged.connect(print)

gain = FloatSlider(minimum=-12, maximum=12, value=3.5, decimals=1, step=0.1, suffix=" dB")
window = RangeSlider(minimum=0, maximum=120, values=(20, 85), suffix=" s")
gain.valueChanged.connect(print)
window.valuesChanged.connect(lambda low, high: print(low, high))

channels = MultiSelectComboBox(items=["Temperature", "Pressure", "Humidity"])
channels.setSelectedItems(["Temperature"])
channels.selectionChanged.connect(print)
```

- `FileLineEdit` accepts typed paths and single local file drops. An empty
  field is valid. Open mode checks for an existing file. Save mode checks
  the parent directory and never writes a file. The save dialog appends
  a missing extension when exactly one is allowed. Check `text()` and
  `isValid()` before using the path. File checks run after a 180 ms pause
  in typing. Pressing Enter, leaving the field, calling `setText()` or
  checking `isValid()` completes pending validation immediately.
- Read or write sliders with `value()` and `setValue(x)`, or `values()` and
  `setValues(low, high)`. Both support `setRange`, `setDecimals`, `setSingleStep`
  and `setSuffix`. Use the arrow keys to step, Home and End to move to a
  limit, and Space to switch between range handles.
- `MultiSelectComboBox` uses unique option labels. Search filters the list.
  **Select matches** and **Clear matches** affect visible results only.
  Press Enter to toggle a match, Esc to close, or click a pill to remove it.
  The methods `selectAll()` and `clearSelection()` act on the full list.
  `selectedItems()` returns selections in their original order. Selected pills
  wrap to two rows by default. Tab to **+N more** and press Space to expand
  them. Long expanded selections scroll within the form. Use
  `max_pill_rows=None` to always show all pills. A standalone
  `PillSelector` shows all pills unless you call `setMaximumRows(n)`.
- `RegexLineEdit` and `StringFilterLineEdit` update their validity before
  emitting `textChanged`. An invalid filter matches no records. An empty or
  disabled filter matches every record. When space is tight, open **More
  options** in the regex field to change case or multiple-pattern settings.
- `SearchableComboBox` searches existing items. Accepting a suggestion emits
  `activated` once. Pressing Enter on free text leaves the list unchanged.
- In `HistoryComboBox`, press Up to browse older entries and Down to return
  to the draft.

### Star ratings

`StarRatingWidget` defaults to five stars. Pass a positive integer as
`max_stars` to change the scale. The initial value is zero for an unrated item.

```python
from pyqt_widget_kit import StarRatingWidget

rating = StarRatingWidget()
score = StarRatingWidget(max_stars=10, value=7)
rating.valueChanged.connect(print)
rating.setValue(4)
```

Hover to preview a whole-star rating. Click or drag and release to commit it.
Use the arrow keys to step, End to select all stars, or Home to clear.
Read the current rating with `value()` and reset it with `clear()`.
See the [five- and ten-star examples](docs/themes/star-ratings.png) under
**Values & choices** in the gallery.

### Reorderable lists

Both editable lists append when you omit the row number. Use `row=0` to
insert at the beginning. Click **Add row** in an empty list. Select a row
and press F2 or Enter to edit it. Use Alt+Up or Alt+Down to move the row,
or drag its handle. Delete removes the selected row when the list has focus.

Call `undo()` and `redo()` to reverse or repeat removals and moves. The list
accepts the platform undo and redo shortcuts when focused. Text editors keep
their own editing shortcuts. Clearing or replacing the list resets row history.

- `EditableStringListWidget` paints idle rows and creates editors on demand.
- `DynamicRowListWidget.from_list()` expects one value per editor in factory
  order. If a row cannot be restored, the existing rows stay intact. Spin
  box values must fit the configured range, and `QSpinBox` requires a whole
  number.
- For large lists with a uniform factory, use
  `DynamicRowListWidget(factory, lazy=True)`. The kit validates imports with
  one representative row and creates editors as rows scroll into view.
  Every factory call must return the same field types, choices and ranges.
  Store values that round-trip through `to_list()` and `from_list()`.
  Use eager mode for factories with per-row configuration or extra state.
  Calling `itemWidget(item)` keeps that row's editor alive.

## Charts

Use `ScatterFigureWidget` for points with metadata, click signals, or
rectangular selection.

```python
from pyqt_widget_kit import ScatterFigureWidget

figure = ScatterFigureWidget()
figure.add_points(
    [1.0, 2.0],
    [3.0, 4.0],
    series_name="Batch A",
    metadata=[{"filepath": "a.h5"}, {"filepath": "b.h5"}],
)
figure.pointClicked.connect(print)
figure.show()
```

Point clicks and rectangle selections return the original data coordinates,
including on logarithmic axes. The fields `series`, `index`, `x`, `y`, and
`metadata` are reserved. The full caller-supplied dictionary is available in
`point["metadata"]`. Other keys such as `filepath` are also available directly.
Selection ignores hidden series and emits an empty list when cleared.

For live inputs, submit arrays to `queue_points` on the GUI thread. The
default 33 ms timer groups updates by series and fits the plot once. Use
`auto_range=False` to preserve the current zoom. The synchronous
`add_points` method still returns indices immediately.

```python
figure.set_update_interval(50)
figure.queue_points([3.0], [5.0], series_name="Batch A", metadata=[{"filepath": "c.h5"}])
figure.flush_points()  # Optional when you need the new points immediately
```

Clearing the chart also discards pending points. Renaming a series keeps
its queued samples. By default, each series retains every point. Use
`ScatterFigureWidget(max_points=10_000)` to retain the newest 10,000 samples
per series. The limit also bounds pending batches. When older samples expire,
indices start at zero again. Use a metadata field for a stable sample ID.
`add_points()` returns the indices of newly added samples retained after trimming.

`BaseFigureWidget` includes a toolbar for changing the plot title, axis titles,
lines, and markers.

```python
from pyqt_widget_kit import BaseFigureWidget

figure = BaseFigureWidget()
figure.add_dataset([2.0, 3.5, 3.0], name="Measurements")
figure.set_titles("", "Sample", "Value")
figure.show()
```

Hover over the chart or focus it and press **Alt+T** to reach the toolbar.
Use **Tab** to move between controls, **Space** to activate one, and **Esc**
to leave the toolbar. On narrow charts, open **More plot actions** for the
remaining controls. The gear opens plot options. **Auto range** fits the
visible series in one step.

`FigureSettingsPanel(figure)` creates a reusable control strip for either
figure class. Add it and the figure to the same layout. Pass
`orientation=Qt.Orientation.Vertical` to create a sidebar. Each control
updates only its setting. The panel follows `figure.settingsChanged` when
the toolbar, a second panel, or application code changes the plot.
See the [line chart](examples/base_figure_demo.py) and
[scatter plot](examples/scatter_figure_demo.py) examples.

`add_vertical_region(start, end, bounds=...)` takes data coordinates on
linear and log axes. The returned pyqtgraph item's `getRegion()` uses
view coordinates, which are base-10 exponents on log X.

## Icons

Use a package-relative SVG path for a button that follows the Qt palette.
For example, `IconButton("svg/folder.svg", "Browse")` uses the bundled folder
icon. Missing interface icons display `svg/dummy.svg`. See [icons.md](icons.md)
for the list and chart icons and how to add artwork.

## Themes and stylesheets

**Existing applications** can construct kit widgets directly. They inherit the
host's Qt style, palette and font. Importing the package and creating controls
leave the application's appearance settings untouched.

For widget-specific styling, append the kit sheet once, after the host's rules.
Keep a copy of the original QSS if you rebuild it later.

```python
from pyqt_widget_kit import load_stylesheets

host_qss = app.styleSheet()
app.setStyleSheet(host_qss + "\n" + load_stylesheets())
```

With no arguments, `load_stylesheets()` loads only `widgets.qss`. It scopes rules
to the kit, including inline actions, multi-select popups and plot toolbars.
Standard controls retain their host styling. File, pattern and filter inputs
show a diamond button for invalid input. Hover or click to read the error.
Screen readers can access the message with or without a stylesheet.

**Application-wide styling** is opt-in. Set your Qt style and font first, then
call `apply_theme` on your existing `QApplication`. It replaces the palette and
stylesheet for open and future widgets. Layout margins set by the application
remain under its control.

```python
from pyqt_widget_kit import apply_theme, restore_theme

apply_theme(
    app, "system", density="compact", accent="#276cc9",
    extra_qss="QLineEdit#serialNumber { font-weight: bold; }",
)

# Later, in a settings handler
apply_theme(app, "dark")  # Keep the density, accent and extra QSS
apply_theme(app, "light", accent=None, error=None)  # Use default colors
restore_theme(app)  # Return to the palette and QSS saved on the first call
```

Choose `"light"`, `"dark"` or `"system"`. System mode follows Qt's color
scheme at startup and while running, with light as the fallback for an
unknown scheme. Choosing light or dark or calling `restore_theme(app)`
stops tracking system changes.

| Density | Sizing | Reference |
| --- | --- | --- |
| `comfortable` (default) | 32 px minimum input height and 8 px kit spacing | [Light](docs/themes/comparison-light.png) |
| `compact` | 26 px minimum input height and 5 px kit spacing | [Dark](docs/themes/comparison-dark.png) |
| `native` | Qt's normal sizing for standard widgets, with theme colors and kit styling | [Native spacing](docs/themes/comparison-native.png) |

### Stylesheet order and overrides

Comfortable and compact themes load `controls.qss`, `buttons.qss`,
`containers.qss`, `views.qss`, `menus.qss`, `scrollbars.qss`, then `widgets.qss`.
Native density loads only `widgets.qss`. In every density, `extra_qss` comes
last. Use targeted selectors with sufficient specificity for app-specific
overrides. Omitted options keep their previous values across theme changes.
Pass `extra_qss=""` to clear overrides or `None` for either color to reset it.

Use `available_stylesheets()` to list bundled files. For a custom combination,
`load_stylesheets("controls.qss", "widgets.qss")` renders named sheets in the
supplied order. Use the loaders to resolve template values and SVG paths.

### Visual checks

Run `python -m pyqt_widget_kit.gallery` and open **Qt comparison**. Switch
between **Host defaults**, **Kit only** and **Application theme** in the
sidebar. The other tabs show [standard controls](docs/themes/controls-light.png)
and [views and menus](docs/themes/views-dark.png). To regenerate the
reference images from an editable checkout, run `python tests/render_gallery.py`
with Segoe UI installed. It uses Qt Fusion, 9 pt at 96 DPI, and offscreen rendering.
The [native](docs/themes/inputs-native.png), [compact](docs/themes/inputs-compact.png)
and [comfortable](docs/themes/inputs-comfortable.png) input references cover
a narrow invalid regex, dark file icons, a long selection and mirrored pills.

Run `python tests/render_gallery.py --check` to compare the reference images
without overwriting them. Use the same Qt version and fonts for pixel comparisons.
Run `python tests/benchmark_widgets.py` for median timings over three local runs
of pill removal, list construction and queued scatter updates.

## Releases and Updates

New public versions are announced on
[GitHub Releases](https://github.com/anthony-bouh/pyqt-widget-kit/releases).
To receive notifications, open the repository on GitHub and choose
`Watch` -> `Custom` -> `Releases`.

The project follows [Semantic Versioning](https://semver.org/) for release
numbers:

- `MAJOR` changes can break existing user code.
- `MINOR` changes add backward-compatible features.
- `PATCH` changes fix bugs without changing the public API.

From `1.0.0` onward, breaking public API changes should use a new major
version. Breaking changes are called out in the release notes and in the
[changelog](CHANGELOG.md).

GitHub releases include the changelog entry and a summary of merged pull
requests. Use labels such as `breaking-change`, `enhancement`, `bug`,
`documentation`, and `dependencies` to group changes in the release notes.

To publish a release, update `pyproject.toml` and `CHANGELOG.md` and commit
the changes. The following commands read the installed project version from
an up-to-date editable installation and push the matching tag.

```bash
tag="v$(python -c 'from importlib.metadata import version; print(version("pyqt-widget-kit"))')"
git tag -a "$tag" -m "$tag"
git push origin main "$tag"
```

The release workflow runs automatically for pushed `vX.Y.Z` tags. If the tag
event was missed, run the `Release` workflow manually from the commit you want
to release and provide the same tag. If that tag does not exist yet, the manual
workflow creates it from the selected commit before publishing the release.

## Project Layout

```text
src/pyqt_widget_kit/        Package source code
src/pyqt_widget_kit/svg/    Bundled interface and file-type icons
tests/                    Automated tests
examples/                 Small runnable examples
```
