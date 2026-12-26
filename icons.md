# Widget icons

All built-in widgets have SVG artwork. No icons are missing.

## List and chart controls

| Bundled SVG | Where it appears | Symbol |
| --- | --- | --- |
| [duplicate.svg](src/pyqt_widget_kit/svg/duplicate.svg) | Duplicate row in both lists | Two overlapping squares |
| [grip-lines-horizontal.svg](src/pyqt_widget_kit/svg/grip-lines-horizontal.svg) | Row drag handle and chart Y grid toggle | Two horizontal lines |
| [grip-lines-vertical.svg](src/pyqt_widget_kit/svg/grip-lines-vertical.svg) | Chart X grid toggle | Two vertical lines |
| [square-crosshair.svg](src/pyqt_widget_kit/svg/square-crosshair.svg) | Chart crosshair toggle | Crosshair inside four corners |
| [square-dashed-circle-plus.svg](src/pyqt_widget_kit/svg/square-dashed-circle-plus.svg) | Add a chart region | Dashed square with a plus badge |
| [square-dashed-circle-minus.svg](src/pyqt_widget_kit/svg/square-dashed-circle-minus.svg) | Clear chart regions | Empty dashed square |

The menu uses `dots.svg`, auto range uses `fit-page.svg`, and PNG export uses
`page-image.svg`. The chart legend uses the list symbol in `text.svg`.
Both lists use `trash.svg` with a red tint.

## Adding icons

Place monochrome SVGs with a transparent background and square `viewBox` in
[src/pyqt_widget_kit/svg](src/pyqt_widget_kit/svg/). Check them at 14 px for
buttons and 10 px for row handles. Missing interface files fall back to
[dummy.svg](src/pyqt_widget_kit/svg/dummy.svg).
