# Widget icons

Use `from pyqt_widget_kit import icons` to get any bundled SVG as a Qt
icon. For example, `icons.folder_open()` uses `folder-open.svg`.
`icons.file_pdf()` uses the color PDF icon and `icons.file_pdf_mono()`
uses the one that follows the application palette.

Open **Icons** in the [gallery](README.md#icons) to search the catalog,
preview a size or tint, and copy a Python snippet.

## Action buttons

| Button | Bundled SVG | Action |
| --- | --- | --- |
| `AddButton` | [plus-small.svg](src/pyqt_widget_kit/svg/plus-small.svg) | Add an item |
| `RemoveButton` | [minus-small.svg](src/pyqt_widget_kit/svg/minus-small.svg) | Remove a row from a list |
| `DeleteButton` | [trash.svg](src/pyqt_widget_kit/svg/trash.svg) | Delete an item permanently |
| `DuplicateButton` | [duplicate.svg](src/pyqt_widget_kit/svg/duplicate.svg) | Copy a row |
| `ClearButton` | [cross-small.svg](src/pyqt_widget_kit/svg/cross-small.svg) | Clear a field or selection |
| `BrowseButton` | [folder-open.svg](src/pyqt_widget_kit/svg/folder-open.svg) | Choose a file |
| `ConfirmButton` | [check.svg](src/pyqt_widget_kit/svg/check.svg) | Accept a selection |

`OnOffButton` draws a sliding switch with Qt. Its `icon()` method still
provides [toggle-off.svg](src/pyqt_widget_kit/svg/toggle-off.svg) or
[toggle-on.svg](src/pyqt_widget_kit/svg/toggle-on.svg) for the current state.

The directory picker uses `BrowseButton` with [folder.svg](src/pyqt_widget_kit/svg/folder.svg).
The deletion icon uses the theme's error color. See the [usage examples](README.md#action-buttons).

## Star ratings

`StarRatingWidget` uses [star.svg](src/pyqt_widget_kit/svg/star.svg) for both
filled and outlined stars. Selected stars use the palette highlight color.

## List and chart controls

| Bundled SVG | Where it appears | Symbol |
| --- | --- | --- |
| [grip-lines-horizontal.svg](src/pyqt_widget_kit/svg/grip-lines-horizontal.svg) | Row drag handle and chart Y grid toggle | Two horizontal lines |
| [edit.svg](src/pyqt_widget_kit/svg/edit.svg) | Edit a settings list entry | Pencil |
| [grip-lines-vertical.svg](src/pyqt_widget_kit/svg/grip-lines-vertical.svg) | Chart X grid toggle | Two vertical lines |
| [square-crosshair.svg](src/pyqt_widget_kit/svg/square-crosshair.svg) | Chart crosshair toggle | Crosshair inside four corners |
| [square-dashed-circle-plus.svg](src/pyqt_widget_kit/svg/square-dashed-circle-plus.svg) | Add a chart region | Dashed square with a plus badge |
| [square-dashed-circle-minus.svg](src/pyqt_widget_kit/svg/square-dashed-circle-minus.svg) | Clear chart regions | Empty dashed square |

The menu uses `dots.svg`, auto range uses `fit-page.svg`, and PNG export uses
`page-image.svg`. The chart legend uses the list symbol in `text.svg`.

## Adding icons

Place monochrome SVGs with a transparent background and square `viewBox` in
[src/pyqt_widget_kit/svg](src/pyqt_widget_kit/svg/). Register the corresponding
Python name in [icons.py](src/pyqt_widget_kit/icons.py) for autocomplete
and gallery discovery. Check new icons at 14 px for
buttons and 10 px for row handles. Missing interface files fall back to
[dummy.svg](src/pyqt_widget_kit/svg/dummy.svg).
