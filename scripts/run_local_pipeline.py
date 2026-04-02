"""
Run end-to-end without Dagster UI: init DB → ingest PDF → merge → gold.
Usage (from repo root):
  python scripts/run_local_pipeline.py
  python scripts/run_local_pipeline.py --pdf data/raw_pdfs/hankook/file.pdf --ingest-brand hankook_laufenn
  python scripts/run_local_pipeline.py --ingest-supplier-folders
  python scripts/run_local_pipeline.py --ingest-supplier-folders --export --merge-supplier-pdfs
  python scripts/run_local_pipeline.py --run-id <uuid>   # merge+gold only (staging already loaded)
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from src.db.schema import init_database  # noqa: E402
from src.pipeline.gold_refresh import refresh_gold_tire_priced  # noqa: E402
from src.pipeline.pdf_to_staging import ingest_pdf_to_staging  # noqa: E402
from src.pipeline.pdf_merge import merge_supplier_folders_to_pdf  # noqa: E402
from src.pipeline.supplier_folder_ingest import collect_supplier_pdf_jobs  # noqa: E402
from src.transformations.merge_phase import merge_staging_run_into_master  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="Local tire pipeline (DuckDB).")
    ap.add_argument(
        "--ingest-supplier-folders",
        action="store_true",
        help=(
            "Ingest every *.pdf under michelin/, continental/, hankook/, hancook/ "
            "inside --folders-root (one run_id, one merge into master + gold). "
            "Ignores --pdf when set."
        ),
    )
    ap.add_argument(
        "--pdf",
        default=None,
        help="Single PDF (repo-relative or absolute). Default when not using batch or --run-id.",
    )
    ap.add_argument("--ingest-brand", default="hankook_laufenn")
    ap.add_argument(
        "--folders-root",
        default="data/raw_pdfs",
        help="Root directory for --ingest-supplier-folders (repo-relative or absolute)",
    )
    ap.add_argument(
        "--hankook-ingest-brand",
        default="hankook_laufenn",
        help="extractors.yaml key for hankook/ hancook/ folders (default: combined HK+LF list)",
    )
    ap.add_argument(
        "--db",
        default="data/warehouse.duckdb",
        help="DuckDB file relative to repo root",
    )
    ap.add_argument(
        "--run-id",
        default="",
        help="Existing staging run_id: skip ingest and only merge+gold",
    )
    ap.add_argument(
        "--export",
        action="store_true",
        help="After pipeline, write CSVs to data/exports/ (see scripts/export_warehouse.py).",
    )
    ap.add_argument(
        "--merge-supplier-pdfs",
        action="store_true",
        help=(
            "Merge every PDF under supplier subfolders (same discovery as batch ingest) "
            "into one human-readable PDF."
        ),
    )
    ap.add_argument(
        "--merge-supplier-pdfs-out",
        default="data/exports/supplier_price_lists_merged.pdf",
        help="Output path when --merge-supplier-pdfs is set",
    )
    args = ap.parse_args()

    # Default single-file path when not using batch or merge-only mode
    if (
        args.pdf is None
        and not args.ingest_supplier_folders
        and not args.run_id.strip()
    ):
        args.pdf = "data/raw_pdfs/hankook/HK LF PCLT Price List_2025 july.pdf"

    db_path = ROOT / args.db if not Path(args.db).is_absolute() else Path(args.db)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    if args.run_id.strip():
        run_id = args.run_id.strip()
        print(f"merge+gold only, run_id={run_id}")
    else:
        run_id = str(uuid.uuid4())
        print(f"run_id={run_id} (save this for Dagster merge config)")

    conn = duckdb.connect(str(db_path))
    try:
        init_database(conn)
        if not args.run_id.strip():
            if args.ingest_supplier_folders and args.pdf:
                print("Note: --ingest-supplier-folders set; ignoring --pdf.")
            if args.ingest_supplier_folders:
                folders_root = (
                    ROOT / args.folders_root
                    if not Path(args.folders_root).is_absolute()
                    else Path(args.folders_root)
                )
                jobs = collect_supplier_pdf_jobs(
                    folders_root,
                    hankook_ingest_brand=args.hankook_ingest_brand,
                )
                if not jobs:
                    print(
                        f"No PDFs found under {folders_root} "
                        f"(expected subfolders michelin, continental, hankook or hancook)."
                    )
                    sys.exit(1)
                total = 0
                for pdf, ingest_key in jobs:
                    n = ingest_pdf_to_staging(conn, pdf, ingest_key, run_id)
                    total += n
                    print(f"  {ingest_key}: {pdf.name} -> {n} rows")
                print(f"ingested_rows_total={total} (files={len(jobs)})")
            else:
                pdf = (
                    ROOT / args.pdf
                    if not Path(args.pdf).is_absolute()
                    else Path(args.pdf)
                )
                n = ingest_pdf_to_staging(conn, pdf, args.ingest_brand, run_id)
                print(f"ingested_rows={n}")
        stats = merge_staging_run_into_master(conn, run_id)
        print(f"merge={stats}")
        n_gold = refresh_gold_tire_priced(conn)
        print(f"gold_rows={n_gold}")
    finally:
        conn.close()

    print("done. Example: python -c \"import duckdb; print(duckdb.connect(r'%s').sql('FROM gold.tire_priced LIMIT 3').fetchall())\"" % db_path.as_posix().replace("'", "''"))
    # Merge PDFs before CSV export so a locked Excel export cannot skip this step.
    if args.merge_supplier_pdfs:
        folders_root = (
            ROOT / args.folders_root
            if not Path(args.folders_root).is_absolute()
            else Path(args.folders_root)
        )
        merge_out = Path(args.merge_supplier_pdfs_out)
        if not merge_out.is_absolute():
            merge_out = ROOT / merge_out
        try:
            n_m, merge_paths = merge_supplier_folders_to_pdf(
                folders_root,
                merge_out,
                hankook_ingest_brand=args.hankook_ingest_brand,
            )
        except ValueError as e:
            print(e)
            sys.exit(1)
        print(f"merged_supplier_pdfs -> {merge_out} ({n_m} files)")

    if args.export:
        subprocess.check_call(
            [sys.executable, str(ROOT / "scripts" / "export_warehouse.py"), "--db", str(db_path)],
        )


if __name__ == "__main__":
    main()
