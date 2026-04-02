"""Merge multiple PDF files into one document (e.g. supplier price books for human review)."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader, PdfWriter

from src.pipeline.supplier_folder_ingest import collect_supplier_pdf_jobs


def merge_pdf_paths(pdf_paths: list[Path], destination: Path) -> None:
    """Append all pages from each PDF in order; creates parent dirs for ``destination``."""
    if not pdf_paths:
        raise ValueError("merge_pdf_paths: no input PDFs")
    writer = PdfWriter()
    for path in pdf_paths:
        reader = PdfReader(str(path))
        for page in reader.pages:
            writer.add_page(page)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Path(destination).open("wb") as f:
        writer.write(f)


def merge_supplier_folders_to_pdf(
    folders_root: Path,
    destination: Path,
    *,
    hankook_ingest_brand: str = "hankook_laufenn",
) -> tuple[int, list[Path]]:
    """
    Discover PDFs the same way as batch ingest, merge in that order, write ``destination``.

    Returns (number of files merged, list of paths).
    """
    jobs = collect_supplier_pdf_jobs(
        folders_root,
        hankook_ingest_brand=hankook_ingest_brand,
    )
    paths = [p for p, _ in jobs]
    if not paths:
        raise ValueError(
            f"No supplier PDFs under {folders_root} "
            f"(expected subfolders michelin, continental, hankook or hancook)."
        )
    merge_pdf_paths(paths, destination)
    return len(paths), paths
