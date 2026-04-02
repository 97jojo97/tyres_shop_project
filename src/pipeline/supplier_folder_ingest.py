"""Discover supplier PDFs under ``data/raw_pdfs/<brand>/`` and map folders to ingest keys."""

from __future__ import annotations

from pathlib import Path

# Subfolder names (matched case-insensitively) → default extractors.yaml ingest keys.
# Hankook family folders default to the combined HK+Laufenn extractor used by the HK LF lists.
_FOLDER_DEFAULT_INGEST: dict[str, str] = {
    "michelin": "michelin",
    "continental": "continental",
    "hankook": "hankook_laufenn",
    "hancook": "hankook_laufenn",
}


def _pdfs_in_directory(dir_path: Path) -> list[Path]:
    if not dir_path.is_dir():
        return []
    return sorted(
        p for p in dir_path.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"
    )


def resolve_folder_ingest_brand(
    folder_name: str,
    *,
    hankook_ingest_brand: str,
) -> str | None:
    key = folder_name.strip().casefold()
    if key not in _FOLDER_DEFAULT_INGEST:
        return None
    default = _FOLDER_DEFAULT_INGEST[key]
    if key in ("hankook", "hancook"):
        return hankook_ingest_brand.strip()
    return default


def collect_supplier_pdf_jobs(
    folders_root: Path,
    *,
    hankook_ingest_brand: str = "hankook_laufenn",
) -> list[tuple[Path, str]]:
    """
    Return sorted list of (pdf_path, ingest_brand_key) for all PDFs under known brand folders.

    Each known subfolder of ``folders_root`` is scanned; unknown subfolders are ignored.
    Jobs are ordered by (ingest_brand_key, pdf_path) for stable runs.
    """
    root = folders_root.expanduser().resolve()
    jobs: list[tuple[Path, str]] = []
    if not root.is_dir():
        return jobs

    for child in sorted(root.iterdir(), key=lambda p: p.name.casefold()):
        if not child.is_dir():
            continue
        ingest = resolve_folder_ingest_brand(
            child.name, hankook_ingest_brand=hankook_ingest_brand
        )
        if ingest is None:
            continue
        for pdf in _pdfs_in_directory(child):
            jobs.append((pdf, ingest))

    jobs.sort(key=lambda t: (t[1], str(t[0]).casefold()))
    return jobs
