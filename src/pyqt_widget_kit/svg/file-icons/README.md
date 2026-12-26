# SVG file icons

The `black` and `color` folders each contain icons for 27 extensions and a question mark for unknown file types. The icons use a 24 × 24 viewBox and a 512 × 512 default size. The page opening and letters are transparent, so the background shows through.

![Preview of the bundled color icons](file-icons-preview.png)

## Generate your own

Run these commands in the extracted folder with Python 3.8 or later. No installations beyond Python are required. On Windows, you can use `py` in place of `python`.

```sh
python file_icons.py .xlsx docx html h5 py
python file_icons.py json --color "#008577" --out custom
python file_icons.py --all --palette --out color
python file_icons.py --all --out black
```

- Supply one or more extensions using A–Z and 0–9, optionally with a leading dot. Omit the base filename.
- Labels show the first four characters in uppercase. **PY**, **XLS** and **XLSX** use the same letter size and spacing. Each label is centered.
- The filename keeps the full extension. For example, `jsonl` creates `file-jsonl.svg` displaying **JSON**.
- Output goes to `icons` unless you set `--out`. Running the same command again replaces files with matching names.
- The default fill is black. Use `--color` for one custom fill or `--palette` for colors by label. The palette uses slate for unknown labels. Edit the PALETTE dictionary to change the defaults.
- For inline SVG that inherits CSS text color, use `--color currentColor`.

## Use from Python

```python
from pathlib import Path
from file_icons import make_svg

Path("file-h5.svg").write_text(make_svg("h5", "#5447A3"), encoding="utf-8")
```
