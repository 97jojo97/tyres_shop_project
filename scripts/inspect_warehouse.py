"""
Print schema, row counts, and samples for all tables in data/warehouse.duckdb.
Usage (repo root):
  python scripts/inspect_warehouse.py
  python scripts/inspect_warehouse.py --db data/other.duckdb
  python scripts/inspect_warehouse.py --export-gold exports/gold.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/warehouse.duckdb")
    ap.add_argument(
        "--export-gold",
        default="",
        help="If set, writes gold.tire_priced to this CSV path (under repo if relative).",
    )
    args = ap.parse_args()
    db = Path(args.db)
    if not db.is_absolute():
        db = ROOT / db
    if not db.is_file():
        print(f"No database at {db}")
        sys.exit(1)

    con = duckdb.connect(str(db), read_only=True)
    try:
        tables = con.sql(
            """
            SELECT table_schema, table_name
            FROM information_schema.tables
            WHERE table_schema IN ('bronze', 'silver', 'gold')
            ORDER BY 1, 2
            """
        ).fetchall()
        print(f"=== {db} ===\n")
        for schema, name in tables:
            fq = f"{schema}.{name}"
            n = con.sql(f"SELECT COUNT(*) FROM {fq}").fetchone()[0]
            print(f"## {fq}  ({n} rows)")
            print(con.sql(f"DESCRIBE {fq}").fetchdf().to_string(index=False))
            print()
            print(con.sql(f"SELECT * FROM {fq} LIMIT 5").to_df().to_string())
            print("\n" + "-" * 72 + "\n")

        if args.export_gold.strip():
            out = Path(args.export_gold.strip())
            if not out.is_absolute():
                out = ROOT / out
            out.parent.mkdir(parents=True, exist_ok=True)
            con.sql(
                f"COPY gold.tire_priced TO '{out.as_posix()}' (HEADER, DELIMITER ',');"
            )
            print(f"Wrote {out}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
