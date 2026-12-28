#!/usr/bin/env python3
"""Generate transparent file icons as self-contained SVG paths (Python 3.8+).

    python file_icons.py unknown --color "#64748B"
    python file_icons.py xlsx docx html h5 py sqlite sqlite3 db
    python file_icons.py csv --color "#008577" --out green
    python file_icons.py --all --palette --out color
    python file_icons.py --all --out black

The filename retains the full extension. Labels show up to four characters.
"""
import argparse
import re
from pathlib import Path

MAX_LABEL_LENGTH = 4
# One condensed size for every label. Even four W glyphs fit in 17 viewBox units.
GLYPH_SCALE_X = 0.64
GLYPH_SCALE_Y = 0.8
LETTER_GAP = 100

PALETTE = {
    "xls": "#167549", "doc": "#2457B8", "h5": "#5447A3", "txt": "#475569",
    "ppt": "#C44322", "tex": "#00747D", "py": "#306998", "jpg": "#AD3B76",
    "png": "#704AC2", "css": "#2168B2", "zip": "#9D610C", "rar": "#864498",
    "csv": "#128060", "php": "#545D9C", "exe": "#394458", "htm": "#D34B16",
    "mpg": "#944195", "wav": "#09778C", "gif": "#BD3370", "git": "#DC4628",
    "pdf": "#CD2532", "iso": "#486481", "sql": "#6851A2", "sqlite": "#0875A5",
}
PALETTE.update({
    "xlsx": PALETTE["xls"], "docx": PALETTE["doc"], "pptx": PALETTE["ppt"],
    "html": PALETTE["htm"], "jpeg": PALETTE["jpg"],
})
for suffix in ("sqlite2", "sqlite3", "sqlitedb", "db", "db2", "db3", "s2db", "s3db", "sl2", "sl3"):
    PALETTE[suffix] = PALETTE["sqlite"]

# The regular four-character prefix would render every SQLite variant as SQLI.
SHORT_LABELS = {"sqlite": "SQL", "sqlite2": "SQL2", "sqlite3": "SQL3", "sqlitedb": "SQDB"}

# The page outline and folded corner are based on the provided 24-unit templates.
PAGE = ("M20.389 4.268L17.732 1.611C16.693 .572 15.313 0 13.843 0H7.5"
        "C4.467 0 2 2.467 2 5.5V18.5C2 21.533 4.467 24 7.5 24H16.5"
        "C19.533 24 22 21.533 22 18.5V8.157C22 6.688 21.428 5.307 20.389 4.268Z"
        "M5 12V5.5C5 4.122 6.122 3 7.5 3H13V7C13 8.105 13.895 9 15 9H19V12Z")

# Width and absolute outline coordinates in hundredths of a viewBox unit.
# The built-in alphabet includes outlines adapted from the CSV, PDF and ISO samples.
# Each glyph is 600 units tall. Counters are separate closed contours.
GLYPHS = {
    "?": (408, "M4 122C28 46 107 0 204 0C322 0 408 71 408 173C408 258 363 303 288 332Q262 346 262 363C262 440 144 440 144 363C144 306 179 278 234 246C274 223 288 204 288 174C288 138 256 115 205 115C160 115 131 133 115 166C86 237 -22 197 4 122ZM269 535C269 571 240 600 204 600C168 600 139 571 139 535C139 499 168 470 204 470C240 470 269 499 269 535Z"),
    "C": (381, "M374 494C340 557 273 600 196 600C88 600 1 512 1 403L0 197C0 88 88 0 196 0C272 0 339 43 373 106C395 148 365 198 318 198C295 198 274 186 263 166C251 142 225 126 197 125C157 126 125 158 125 199C125 208 126 387 126 401C125 442 158 474 198 475C226 474 252 458 264 434C275 414 296 402 319 402C366 402 396 452 374 494Z"),
    "S": (433, "M431 446C415 535 330 600 228 600C146 600 69 567 16 509C-7 484 -5 444 20 421C46 398 85 400 108 426C137 457 181 476 228 476C272 476 304 449 308 424C314 390 263 368 248 362C173 334 105 304 105 304C46 266 19 208 28 147C37 83 85 30 151 10C282 -29 391 60 395 63L395 64C421 86 425 125 403 151L402 151C380 177 341 181 315 159C313 157 252 110 187 129C158 138 152 157 151 165C150 171 150 185 164 195C166 195 225 221 290 245C412 290 443 378 430 446L431 446Z"),
    "V": (368, "M367 73L270 538C263 574 231 600 194 600C158 600 127 576 118 541L2 76C-8 37 21 0 60 0C88 0 112 19 119 46L189 328L247 48C253 20 278 0 307 0L308 0C346 0 375 35 367 73Z"),
    "P": (423, "M423 209C423 94 327 0 209 0L100 0C45 0 0 45 0 99L0 539C0 573 28 600 62 600C96 600 124 572 124 539L124 418L208 418C326 418 422 324 422 209L423 209ZM298 209C298 255 257 294 209 294L126 294C126 294 126 124 126 124L210 124C258 124 299 162 299 209L298 209Z"),
    "D": (423, "M423 211C423 95 327 0 209 0L100 0C45 0 0 45 0 100L0 544C0 579 28 600 62 600C96 600 208 600 208 600C326 600 422 505 422 389L422 211L423 211ZM209 125L125 125L125 475C125 475 209 475 209 475C257 475 298 436 298 389L298 211C298 164 257 125 209 125Z"),
    "F": (354, "M354 47C347 20 323 0 293 0L62 0C27 0 0 28 0 61L0 539C0 573 28 600 62 600C96 600 124 572 124 539L124 360L248 360C283 360 310 332 310 299C310 265 282 237 248 237L124 237L124 124L293 124C322 124 347 104 354 77L354 48L354 47Z"),
    "O": (399, "M399 402C399 511 308 600 197 600C89 600 1 512 1 403L0 197C0 88 88 0 197 0C308 0 398 89 398 199L398 200L399 400L399 402ZM274 200L274 402C274 441 240 474 199 475C159 474 127 442 127 401C127 387 126 208 126 199C126 159 158 126 199 125C240 126 274 159 274 199L274 200Z"),
    "A": (438, "M2 523L137 65Q154 0 219 0Q284 0 301 65L436 523C457 604 339 632 316 556L294 476L144 476L122 556C99 632 -19 604 2 523ZM176 357L262 357L219 187Z"),
    "B": (413, "M0 94Q0 0 94 0L216 0C378 0 453 177 358 285C479 402 389 600 218 600L94 600Q0 600 0 506ZM124 120L124 233L214 233C290 233 290 120 214 120ZM124 351L124 480L220 480C309 480 309 351 220 351Z"),
    "E": (364, "M62 0L302 0C385 0 385 124 302 124L124 124L124 235L267 235C350 235 350 357 267 357L124 357L124 476L302 476C385 476 385 600 302 600L62 600Q0 600 0 538L0 62Q0 0 62 0Z"),
    "G": (408, "M0 201C0 89 89 0 203 0C282 0 354 44 386 108C426 188 315 238 277 172C258 139 237 124 203 124C158 124 124 158 124 203L124 397C124 441 158 476 203 476C248 476 284 441 284 397L284 367L245 367C168 367 168 253 245 253L346 253Q408 253 408 315L408 398C408 510 317 600 203 600C89 600 0 510 0 398Z"),
    "H": (412, "M0 62C0 -21 124 -21 124 62L124 234L288 234L288 62C288 -21 412 -21 412 62L412 538C412 621 288 621 288 538L288 358L124 358L124 538C124 621 0 621 0 538Z"),
    "I": (125, "M0 62C0 -21 125 -21 125 62L125 538C125 621 0 621 0 538Z"),
    "J": (384, "M260 62C260 -21 384 -21 384 62L384 403C384 514 301 600 188 600C89 600 0 524 0 422C0 339 116 339 123 413C127 451 152 476 189 476C229 476 260 446 260 402Z"),
    "K": (421, "M0 62C0 -21 124 -21 124 62L124 218L301 23C355 -39 449 43 394 106L225 287L408 499C461 565 366 639 314 578L141 378L124 396L124 538C124 621 0 621 0 538Z"),
    "L": (354, "M0 62C0 -21 124 -21 124 62L124 476L292 476C375 476 375 600 292 600L62 600Q0 600 0 538Z"),
    "M": (546, "M0 538L0 77C0 -12 108 -26 143 45L273 315L403 45C438 -26 546 -12 546 77L546 538C546 620 426 620 426 538L426 289L332 482C306 535 240 535 214 482L120 289L120 538C120 620 0 620 0 538Z"),
    "N": (444, "M0 538L0 73C0 -8 98 -28 134 40L322 359L322 62C322 -21 444 -21 444 62L444 527C444 608 346 628 310 560L122 241L122 538C122 621 0 621 0 538Z"),
    "Q": (431, "M0 201C0 90 91 0 204 0C317 0 408 90 408 201L408 396Q408 449 385 493L415 524C466 581 387 657 333 601L302 568Q260 596 204 596C91 596 0 506 0 395ZM124 201L124 395C124 444 166 480 217 471L190 443C138 386 220 312 271 369L284 383L284 201C284 99 124 99 124 201Z"),
    "R": (422, "M0 538L0 96Q0 0 96 0L213 0C329 0 418 85 418 200Q418 326 307 380L411 503C464 568 367 646 314 578L175 403L124 403L124 538C124 621 0 621 0 538ZM124 124L124 280L213 280C322 280 322 124 213 124Z"),
    "T": (408, "M62 0L346 0C429 0 429 124 346 124L266 124L266 538C266 621 142 621 142 538L142 124L62 124C-21 124 -21 0 62 0Z"),
    "U": (410, "M0 62C0 -21 124 -21 124 62L124 396C124 502 286 502 286 396L286 62C286 -21 410 -21 410 62L410 396C410 508 319 600 205 600C91 600 0 508 0 396Z"),
    "W": (588, "M1 74C-12 -6 106 -31 120 48L177 375L238 178C255 120 333 120 350 178L411 375L468 48C482 -31 600 -6 587 74L501 527C482 622 370 623 345 545L294 376L243 545C218 623 106 622 87 527Z"),
    "X": (424, "M10 96C-33 25 72 -37 115 30L212 186L309 30C352 -37 457 25 414 96L285 299L414 504C457 575 352 637 309 570L212 414L115 570C72 637 -33 575 10 504L139 299Z"),
    "Y": (426, "M7 91C-31 16 79 -39 117 34L213 222L309 34C347 -39 457 16 419 91L275 358L275 538C275 621 151 621 151 538L151 358Z"),
    "Z": (403, "M65 0L334 0C392 0 420 55 391 105L169 476L341 476C424 476 424 600 341 600L69 600C11 600 -17 545 12 495L234 124L65 124C-18 124 -18 0 65 0Z"),
    "0": (404, "M0 202C0 -67 404 -67 404 202L404 398C404 667 0 667 0 398ZM124 202L124 398C124 502 280 502 280 398L280 202C280 98 124 98 124 202Z"),
    "1": (240, "M116 538L116 176L99 190C34 241 -42 147 23 95L120 18C172 -24 240 10 240 71L240 538C240 621 116 621 116 538Z"),
    "2": (397, "M9 112C46 36 109 0 200 0C367 0 455 184 351 320L195 476L335 476C418 476 418 600 335 600L65 600C3 600 -20 532 21 487L253 242C300 196 271 124 200 124Q147 124 117 173C74 243 -30 189 9 112Z"),
    "3": (393, "M19 48C124 -38 384 -19 384 166Q384 247 326 291C370 325 393 367 393 423C393 608 152 649 28 541C-34 487 42 396 106 445C157 487 269 496 269 419Q269 358 169 358C89 358 89 239 169 239Q260 239 260 177C260 113 165 104 96 146C30 189 -33 89 19 48Z"),
    "4": (424, "M243 475L70 475C17 475 -17 431 10 375L168 36C203 -40 316 12 280 88L157 353L243 353L243 257C243 174 367 174 367 257L367 353C444 353 444 475 367 475L367 538C367 621 243 621 243 538Z"),
    "5": (399, "M25 67Q29 0 97 0L329 0C412 0 412 124 329 124L142 124L136 205C274 165 399 254 399 399C399 512 313 600 196 600Q87 600 14 520C-36 457 52 381 110 438Q149 476 196 476C241 476 275 444 275 399C275 317 189 297 108 338C56 364 2 332 7 272Z"),
    "6": (407, "M0 345Q0 147 185 14C251 -35 323 63 261 112Q188 165 155 219C286 178 407 259 407 405C407 665 0 669 0 398ZM124 401C124 505 283 505 283 401C283 297 124 297 124 401Z"),
    "7": (396, "M62 0L327 0C380 0 410 42 389 94L190 561C158 637 43 589 76 513L244 124L62 124C-21 124 -21 0 62 0Z"),
    "8": (404, "M59 285C-50 150 56 0 202 0C348 0 454 150 345 285C479 423 370 600 202 600C34 600 -75 423 59 285ZM139 176C139 259 265 259 265 176C265 93 139 93 139 176ZM124 413C124 507 280 507 280 413C280 319 124 319 124 413Z"),
    "9": (407, "M407 255Q407 453 222 586C156 635 84 537 146 488Q219 435 252 381C121 422 0 341 0 195C0 -65 407 -69 407 202ZM283 199C283 95 124 95 124 199C124 303 283 303 283 199Z"),
}

def extension(value):
    """Normalize an extension, with or without a leading dot."""
    value = value.strip()
    if value in ("", "?"):
        return "unknown"
    if value.startswith("."):
        value = value[1:]
    if not re.fullmatch(r"[A-Za-z0-9]+", value):
        raise ValueError(f"Expected an extension such as .pdf or h5, got {value!r}")
    return value.lower()


def validate_color(value):
    if not re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})|[A-Za-z]+", value):
        raise ValueError("Use #RGB, #RRGGBB, a CSS color name, or currentColor.")
    return value


def palette_color(fmt):
    """Keep the family color for variants such as DOCM."""
    fmt = extension(fmt)
    if fmt == "unknown":
        return "#64748B"
    if fmt in PALETTE:
        return PALETTE[fmt]
    return PALETTE.get(fmt[:MAX_LABEL_LENGTH], PALETTE.get(fmt[:3], "#475569"))


def label_path(label):
    """Center the fixed-size glyphs in the lower half of the page."""
    width = sum(GLYPHS[ch][0] for ch in label) + LETTER_GAP * (len(label) - 1)
    left = (2400 - width * GLYPH_SCALE_X) / 2

    def number(n):
        return f"{n / 100:.3f}".rstrip("0").rstrip(".")

    def translate(pair):
        x, y = map(int, pair.groups())
        return number(left + x * GLYPH_SCALE_X) + " " + number(1800 + (y - 300) * GLYPH_SCALE_Y)

    paths = []
    for ch in label:
        advance, outline = GLYPHS[ch]
        paths.append(re.sub(r"(-?\d+) (-?\d+)", translate, outline))
        left += (advance + LETTER_GAP) * GLYPH_SCALE_X
    return "".join(paths)


def make_svg(fmt, color="#000000"):
    """Return SVG markup for one extension. No font files or packages needed."""
    fmt = extension(fmt)
    label = "?" if fmt == "unknown" else SHORT_LABELS.get(fmt, fmt[:MAX_LABEL_LENGTH].upper())
    title = "Unknown file type" if label == "?" else fmt.upper()
    color = validate_color(color)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        'width="512" height="512">\n'
        f'  <title>{title}</title>\n'
        f'  <path fill="{color}" fill-rule="evenodd" d="{PAGE}{label_path(label)}"/>\n'
        '</svg>\n'
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("formats", nargs="*", help="Extensions, e.g. xlsx .docx html py, or unknown for a question mark")
    parser.add_argument("--all", action="store_true", help="Include all preset formats and the unknown icon")
    parser.add_argument("-o", "--out", type=Path, default=Path("icons"),
                        help="Output directory (default: icons)")
    colors = parser.add_mutually_exclusive_group()
    colors.add_argument("-c", "--color", type=validate_color, default="#000000",
                        help='One fill color, e.g. "#306998" or navy (default: black)')
    colors.add_argument("--palette", action="store_true",
                        help="Use preset colors and slate for unknown formats")
    args = parser.parse_args()
    formats = list(PALETTE) + ["unknown"] if args.all else []
    try:
        formats.extend(extension(fmt) for fmt in args.formats)
    except ValueError as exc:
        parser.error(str(exc))
    if not formats:
        parser.error("Provide at least one extension or use --all.")
    try:
        args.out.mkdir(parents=True, exist_ok=True)
        for fmt in dict.fromkeys(formats):
            fill = palette_color(fmt) if args.palette else args.color
            target = args.out / f"file-{fmt}.svg"
            target.write_text(make_svg(fmt, fill), encoding="utf-8")
            print(target)
    except OSError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
