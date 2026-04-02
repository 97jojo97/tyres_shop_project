"""Size / rim / header helpers for tire PDF rows."""

from __future__ import annotations

import re
from typing import Any

# Typical passenger/light-truck size token inside supplier tables
SIZE_RE = re.compile(
    r"\b(\d{3}/\d{2}\s*ZR\s*\d{2}\.\d|\d{3}/\d{2}\s*ZR\s*\d{2}|\d{3}/\d{2}\s*R\s*\d{2}\.\d|\d{3}/\d{2}\s*R\s*\d{2})\b",
    re.IGNORECASE,
)
RIM_INCHES_RE = re.compile(r"R\s*(\d{2}(?:\.\d)?)\b", re.IGNORECASE)


def norm_header(cell: Any) -> str:
    return " ".join(str(cell or "").split()).strip().lower()


def parse_size_from_text(text: str) -> str | None:
    m = SIZE_RE.search(text or "")
    if not m:
        return None
    return " ".join(m.group(1).split()).upper().replace(" ", "")


def rim_from_size(size_raw: str) -> float | None:
    """Return rim diameter in inches from a normalized size string like 165/60R13."""
    if not size_raw:
        return None
    m = RIM_INCHES_RE.search(size_raw.upper())
    if not m:
        return None
    return float(m.group(1))


def parse_invoice_price(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    for ch in ("$", "€", "£", ",", " "):
        s = s.replace(ch, "")
    s = s.replace("\u00a0", "")
    try:
        return float(s)
    except ValueError:
        return None
