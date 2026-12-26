"""One-based Ur III regnal positions, following Sumerian Networks III."""

import re

REIGNS = {
    "UN": ("Ur-Namma", 18),
    "SH": ("Šulgi", 48),
    "AS": ("Amar-Suen", 9),
    "SS": ("Šū-Suen", 9),
    "IS": ("Ibbi-Suen", 24),
}
YEARS = tuple((r, n) for r, (_, length) in REIGNS.items() for n in range(1, length + 1))
POSITIONS = {year: i for i, year in enumerate(YEARS, 1)}


def position(code: str) -> int:
    """Return a year label's sequence position. Refuse placeholders and annotations."""
    m = re.fullmatch(r"([A-Z]{2})([0-9]{1,2})", code)
    if not m or (m[1], int(m[2])) not in POSITIONS:
        raise ValueError(f"Unknown regnal year: {code!r}")
    return POSITIONS[m[1], int(m[2])]


def year_difference(start: str, end: str) -> int:
    """Signed difference of year indices, not elapsed time or inclusive years."""
    return position(end) - position(start)
