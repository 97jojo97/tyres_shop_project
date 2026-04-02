"""Merge silver.tire_staging (one run_id) into silver.tire_master — phase-in / update / phase-out."""

from __future__ import annotations

from typing import Any


def merge_staging_run_into_master(conn: Any, run_id: str) -> dict[str, int]:
    """
    For staging rows with ``run_id``:
      - insert new natural keys into tire_master,
      - update price + reactivate existing keys,
      - phase-out active master rows for brands present in this staging batch whose
        key is missing from that batch (per-brand scope).
    """
    # QUALIFY avoids DuckDB mis-binding size_raw/brand when ROW_NUMBER sits in a nested SELECT *.
    conn.execute(
        """
        CREATE OR REPLACE TEMPORARY TABLE _staging_run AS
        SELECT run_id, rim_inches, size_raw, brand, pattern, invoice_price
        FROM silver.tire_staging
        WHERE run_id = ?
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY brand, size_raw, pattern ORDER BY loaded_at DESC
        ) = 1;
        """,
        [run_id],
    )

    ins = conn.execute(
        """
        INSERT INTO silver.tire_master (
            rim_inches, size_raw, brand, pattern, invoice_price,
            is_active, last_seen_run_id, first_seen_run_id, updated_at
        )
        SELECT
            s.rim_inches, s.size_raw, s.brand, s.pattern, s.invoice_price,
            TRUE, s.run_id, s.run_id, CURRENT_TIMESTAMP
        FROM _staging_run s
        WHERE NOT EXISTS (
            SELECT 1 FROM silver.tire_master m
            WHERE m.brand = s.brand AND m.size_raw = s.size_raw AND m.pattern = s.pattern
        )
        RETURNING master_id;
        """
    ).fetchall()
    n_ins = len(ins)

    upd = conn.execute(
        """
        UPDATE silver.tire_master m
        SET
            rim_inches = s.rim_inches,
            invoice_price = s.invoice_price,
            is_active = TRUE,
            phased_out_at = NULL,
            last_seen_run_id = s.run_id,
            updated_at = CURRENT_TIMESTAMP
        FROM _staging_run s
        WHERE m.brand = s.brand AND m.size_raw = s.size_raw AND m.pattern = s.pattern
          AND (
            COALESCE(m.invoice_price, -1) != COALESCE(s.invoice_price, -1)
            OR COALESCE(m.rim_inches, -1) != COALESCE(s.rim_inches, -1)
            OR m.is_active = FALSE
          )
        RETURNING m.master_id;
        """
    ).fetchall()
    n_upd = len(upd)

    po = conn.execute(
        """
        UPDATE silver.tire_master m
        SET
            is_active = FALSE,
            phased_out_at = CURRENT_TIMESTAMP,
            updated_at = CURRENT_TIMESTAMP
        WHERE m.is_active = TRUE
          AND m.brand IN (SELECT DISTINCT brand FROM _staging_run)
          AND NOT EXISTS (
            SELECT 1 FROM _staging_run s
            WHERE s.brand = m.brand AND s.size_raw = m.size_raw AND s.pattern = m.pattern
          )
        RETURNING m.master_id;
        """
    ).fetchall()
    n_po = len(po)

    conn.execute("DROP TABLE IF EXISTS _staging_run;")

    return {"inserted": n_ins, "updated": n_upd, "phased_out": n_po}
