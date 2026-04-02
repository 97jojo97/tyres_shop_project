"""Rebuild gold.tire_priced from active silver.tire_master using pricing_config.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.transformations.pricing_engine import load_pricing_config, price_row


def refresh_gold_tire_priced(conn: Any, *, pricing_yaml: Path | None = None) -> int:
    cfg = load_pricing_config(pricing_yaml)
    ver = str(cfg.get("version", ""))
    conn.execute("DELETE FROM gold.tire_priced;")
    masters = conn.execute(
        """
        SELECT master_id, rim_inches, size_raw, brand, pattern, invoice_price
        FROM silver.tire_master
        WHERE is_active = TRUE
        """
    ).fetchall()
    for mid, rim, size_raw, brand, pattern, inv in masters:
        p = price_row(brand, pattern, rim, inv, cfg)
        conn.execute(
            """
            INSERT INTO gold.tire_priced (
                master_id, rim_inches, size_raw, brand, pattern, invoice_price,
                cost, workshop, retail, tyres_shop, pricing_config_version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                mid,
                rim,
                size_raw,
                brand,
                pattern,
                inv,
                p["cost"],
                p["workshop"],
                p["retail"],
                p["tyres_shop"],
                ver,
            ],
        )
    return len(masters)
