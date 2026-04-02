"""Load extracted PDF rows into bronze + silver.tire_staging."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.extractors.registry import extract_tires_from_pdf


def ingest_pdf_to_staging(
    conn: Any,
    pdf_path: Path | str,
    ingest_brand_key: str,
    run_id: str,
) -> int:
    """
    Parse ``pdf_path`` and insert one bronze row + one silver staging row per tire.
    Returns number of tire rows written.
    """
    path = Path(pdf_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")
    rows = extract_tires_from_pdf(path, ingest_brand_key)
    for row in rows:
        raw_payload = {
            **row.raw_row,
            "size_raw": row.size_raw,
            "pattern": row.pattern,
            "invoice_price": row.invoice_price,
            "brand": row.brand,
        }
        conn.execute(
            """
            INSERT INTO bronze.raw_pdf_extractions
                (source_file, ingest_brand, run_id, page_number, raw_payload)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                path.name,
                ingest_brand_key.strip(),
                run_id,
                row.raw_row.get("page"),
                json.dumps(raw_payload),
            ],
        )
        conn.execute(
            """
            INSERT INTO silver.tire_staging
                (run_id, source_path, rim_inches, size_raw, brand, pattern, invoice_price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                run_id,
                str(path),
                row.rim_inches,
                row.size_raw,
                row.brand,
                row.pattern,
                row.invoice_price,
            ],
        )
    return len(rows)
