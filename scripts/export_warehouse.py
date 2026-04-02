"""
Export medallion tables from data/warehouse.duckdb to data/exports/*.csv for Excel review.
Usage (repo root):
  python scripts/export_warehouse.py
  python scripts/export_warehouse.py --db data/warehouse.duckdb --out data/exports
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

def _write_dataframe_csv(df, dest: Path) -> Path:
    """Write CSV; replace existing atomically. If dest is locked (Excel), write *_unlocked.csv."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    try:
        df.to_csv(tmp, index=False, encoding="utf-8-sig")
        try:
            os.replace(tmp, dest)
            return dest
        except OSError:
            alt = dest.with_name(f"{dest.stem}_unlocked{dest.suffix}")
            try:
                os.replace(tmp, alt)
            except OSError:
                tmp.unlink(missing_ok=True)
                raise
            print(
                f"WARNING: could not overwrite {dest} (open in another app?); "
                f"wrote {alt}",
                file=sys.stderr,
            )
            return alt
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


EXPORTS: tuple[tuple[str, str], ...] = (
    ("bronze.raw_pdf_extractions", "bronze_raw_pdf_extractions.csv"),
    ("silver.tire_staging", "silver_tire_staging.csv"),
    ("silver.tire_master", "silver_tire_master.csv"),
    ("gold.tire_priced", "gold_tire_priced.csv"),
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/warehouse.duckdb")
    ap.add_argument("--out", default="data/exports")
    args = ap.parse_args()

    db = Path(args.db)
    if not db.is_absolute():
        db = ROOT / db
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    if not db.is_file():
        print(f"Missing database: {db}")
        sys.exit(1)
    out_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(db), read_only=True)
    try:
        for fq_table, filename in EXPORTS:
            dest = out_dir / filename
            # Avoid DuckDB COPY ... TO on Windows when targets are locked (Excel)
            # or rename/move fails ("Access is denied").
            df = con.execute(f"SELECT * FROM {fq_table}").fetchdf()
            written = _write_dataframe_csv(df, dest)
            n = len(df)
            print(f"{fq_table} -> {written} ({n} rows)")
    finally:
        con.close()


if __name__ == "__main__":
    main()
