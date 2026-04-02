"""Load config/pricing_config.yaml and compute COST, workshop, retail, Tyres Shop (Excel order: COST first)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_DEFAULT = Path(__file__).resolve().parents[2] / "config" / "pricing_config.yaml"


def load_pricing_config(path: Path | None = None) -> dict[str, Any]:
    p = path or _DEFAULT
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _is_rft(pattern: str | None) -> bool:
    return "RFT" in (pattern or "").upper()


def _rim(rim_inches: float | None) -> float:
    return float(rim_inches) if rim_inches is not None else float("nan")


def _cost(E: float | None, rim: float, spec: dict[str, Any]) -> float | None:
    if E is None:
        return None
    c = spec.get("cost") or {}
    if "multiply_invoice" in c:
        return E * float(c["multiply_invoice"])
    if "discount_invoice" in c:
        return E * (1.0 - float(c["discount_invoice"]))
    for step in c.get("rim_discount_steps") or ():
        if "ge" in step and not (rim >= float(step["ge"])):
            continue
        if "eq" in step and not (rim == float(step["eq"])):
            continue
        if "ge" not in step and "eq" not in step and "discount" in step:
            return E * (1.0 - float(step["discount"]))
        if "discount" in step:
            return E * (1.0 - float(step["discount"]))
    return None


def _mc_add(H: float | None, rim: float, w: dict[str, Any], retail: bool) -> float | None:
    if H is None:
        return None
    rmin = float(w.get("rim_min", 13))
    if rim < rmin:
        return None
    b1 = float(w["band1_max"])
    b2 = float(w["band2_max"])
    if rim <= b1:
        return H + float(w["add1"])
    if rim <= b2:
        return H + float(w["add2"])
    if retail:
        mx = float(w["add3_retail_max_rim"])
        if rim <= mx:
            return H + float(w["add3"])
        return None
    return H + float(w["add3_workshop"])


def _workshop(
    brand_key: str, spec: dict[str, Any], rim: float, H: float | None, E: float | None, pattern: str
) -> float | None:
    if brand_key in ("michelin", "continental"):
        return _mc_add(H, rim, spec["mc_add"]["workshop"], retail=False)

    w = spec.get("workshop") or {}
    if brand_key == "glede":
        if _is_rft(pattern) and H is not None:
            return H / float(w["rft_divisor"])
        rmin = float(w["rim_min"])
        if rim < rmin or H is None:
            return None
        if 13 <= rim <= 16:
            return H / float(w["rim_13_16_divisor"])
        if rim > 16:
            return H / float(w["rim_gt16_divisor"])
        return None

    if brand_key in ("duraturn", "ceat"):
        rmin = float(w["rim_min"])
        if rim < rmin or H is None:
            return None
        if 13 <= rim <= 16:
            return H / float(w["rim_13_16_divisor"])
        if rim > 16:
            return H / float(w["rim_gt16_divisor"])
        return None

    if brand_key == "hankook":
        rmin = float(w["rim_min"])
        if rim < rmin or E is None:
            return None
        if 13 <= rim <= 16:
            return E * float(w["rim_13_16_invoice"])
        if rim >= 17:
            return E * float(w["rim_ge17_invoice"])
        return None

    if brand_key == "laufenn":
        if E is None:
            return None
        return E * float(w["multiply_invoice"])
    return None


def _retail(
    brand_key: str, spec: dict[str, Any], rim: float, H: float | None, E: float | None, pattern: str
) -> float | None:
    if brand_key in ("michelin", "continental"):
        return _mc_add(H, rim, spec["mc_add"]["retail"], retail=True)

    r = spec.get("retail") or {}
    if brand_key == "glede":
        if _is_rft(pattern) and H is not None:
            return H / float(r["rft_divisor"])
        rmin = float(r.get("rim_min", 13))
        if rim < rmin or H is None:
            return None
        if 13 <= rim <= 16:
            return H / float(r["rim_13_16_divisor"])
        if rim > 16:
            return H / float(r["rim_gt16_divisor"])
        return None

    if brand_key in ("duraturn", "ceat"):
        rmin = float(r["rim_min"])
        if rim < rmin or H is None:
            return None
        if 13 <= rim <= 16:
            return H / float(r["rim_13_16_divisor"])
        if rim > 16:
            return H / float(r["rim_gt16_divisor"])
        return None

    if brand_key == "hankook":
        rmin = float(r["rim_min"])
        if rim < rmin or E is None:
            return None
        if 13 <= rim <= 16:
            return E * float(r["rim_13_16_invoice"])
        if rim >= 17:
            return E * float(r["rim_ge17_invoice"])
        return None

    if brand_key == "laufenn":
        if E is None:
            return None
        return E * float(r["multiply_invoice"])
    return None


def _tyres_shop(
    brand_key: str,
    spec: dict[str, Any],
    rim: float,
    H: float | None,
    E: float | None,
    pattern: str,
) -> float | None:
    ts = spec.get("tyre_shop") or {}
    if ts.get("empty"):
        return None
    if ts.get("equals_cost"):
        return H
    if "divide_cost" in ts and H is not None:
        return H / float(ts["divide_cost"])
    if brand_key == "glede" and _is_rft(pattern) and H is not None:
        return H / float(ts["rft_divisor"])
    if brand_key == "hankook" and E is not None:
        if 13 <= rim <= 16:
            return E * (1.0 - float(ts["rim_13_16_net"]))
        if rim >= 17:
            return E * (1.0 - float(ts["rim_ge17_net"]))
        return None
    if brand_key == "laufenn" and E is not None:
        return E * float(ts["multiply_invoice"])
    return None


def price_row(
    brand: str,
    pattern: str,
    rim_inches: float | None,
    invoice_price: float | None,
    cfg: dict[str, Any] | None = None,
) -> dict[str, float | None]:
    cfg = cfg or load_pricing_config()
    brand_key = brand.strip().casefold()
    spec = (cfg.get("brands") or {}).get(brand_key)
    if not spec:
        return {"cost": None, "workshop": None, "retail": None, "tyres_shop": None}
    rim = _rim(rim_inches)
    H = _cost(invoice_price, rim, spec)
    return {
        "cost": H,
        "workshop": _workshop(brand_key, spec, rim, H, invoice_price, pattern),
        "retail": _retail(brand_key, spec, rim, H, invoice_price, pattern),
        "tyres_shop": _tyres_shop(brand_key, spec, rim, H, invoice_price, pattern),
    }
