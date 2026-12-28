# SVG file icons

The `black` and `color` folders each contain icons for 39 extensions and a question mark for unknown file types. The icons use a 24 × 24 viewBox and a 512 × 512 default size. The page opening and letters are transparent, so the background shows through.

![Selection of bundled color icons](file-icons-preview.png)

## Database files

| SQLite | SQLite 2 | SQLite 3 | SQLite DB | Database | SQL script |
| --- | --- | --- | --- | --- | --- |
| <img src="color/file-sqlite.svg" width="56" alt="SQL"> | <img src="color/file-sqlite2.svg" width="56" alt="SQL2"> | <img src="color/file-sqlite3.svg" width="56" alt="SQL3"> | <img src="color/file-sqlitedb.svg" width="56" alt="SQDB"> | <img src="color/file-db.svg" width="56" alt="DB"> | <img src="color/file-sql.svg" width="56" alt="SQL"> |
| `.sqlite` | `.sqlite2` | `.sqlite3` | `.sqlitedb` | `.db` | `.sql` |

The database palette also covers `.db2`, `.db3`, `.s2db`, `.s3db`, `.sl2` and `.sl3`.
The SQLite labels above keep the version visible within four characters.

## Generate your own

Run these commands in the extracted folder with Python 3.8 or later. No installations beyond Python are required. On Windows, you can use `py` in place of `python`.

```sh
python file_icons.py .xlsx docx html h5 py sqlite sqlite3 db
python file_icons.py json --color "#008577" --out custom
python file_icons.py --all --palette --out color
python file_icons.py --all --out black
```

- Supply one or more extensions using A–Z and 0–9, optionally with a leading dot. Omit the base filename.
- Except for the SQLite abbreviations above, labels show the first four characters in uppercase. **PY**, **XLS** and **XLSX** use the same letter size and spacing. Each label is centered.
- The filename keeps the full extension. For example, `jsonl` creates `file-jsonl.svg` displaying **JSON**.
- Output goes to `icons` unless you set `--out`. Running the same command again replaces files with matching names.
- The default fill is black. Use `--color` for one custom fill or `--palette` for colors by extension. The palette checks exact extensions before family prefixes and uses slate for unknown labels. Edit the PALETTE dictionary to change the defaults.
- For inline SVG that inherits CSS text color, use `--color currentColor`.

## Use from Python

```python
from pathlib import Path
from file_icons import make_svg

Path("file-h5.svg").write_text(make_svg("h5", "#5447A3"), encoding="utf-8")
```
