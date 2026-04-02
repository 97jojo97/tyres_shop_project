"""
Merge all supplier price PDFs under data/raw_pdfs into one file (reading order matches batch ingest).

Usage (repo root):
  python scripts/merge_supplier_pdfs.py
  python scripts/merge_supplier_pdfs.py --out data/exports/my_bundle.pdf
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.pipeline.pdf_merge import merge_supplier_folders_to_pdf  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Merge michelin/, continental/, hankook|hancook/ PDFs into one document.",
    )
    ap.add_argument(
        "--folders-root",
        default="data/raw_pdfs",
        help="Root containing supplier subfolders (repo-relative or absolute)",
    )
    ap.add_argument(
        "--out",
        default="data/exports/supplier_price_lists_merged.pdf",
        help="Output PDF path (repo-relative or absolute)",
    )
    ap.add_argument(
        "--hankook-ingest-brand",
        default="hankook_laufenn",
        help="Must match batch ingest key for folder ordering (default: HK+LF combined)",
    )
    args = ap.parse_args()

    root = Path(args.folders_root)
    if not root.is_absolute():
        root = ROOT / root
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out

    try:
        n, paths = merge_supplier_folders_to_pdf(
            root,
            out,
            hankook_ingest_brand=args.hankook_ingest_brand,
        )
    except ValueError as e:
        print(e)
        sys.exit(1)

    print(f"Wrote {out} ({n} files)")
    for p in paths:
        print(f"  {p.relative_to(root) if p.is_relative_to(root) else p}")


if __name__ == "__main__":
    main()
