"""Brand → table extractor from YAML."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.extractors.base import BasePdfExtractor, ExtractedTireRow
from src.extractors.config import load_extractor_config
from src.extractors.table_pdf import TablePdfExtractor


def build_extractor_for_brand(
    ingest_brand: str,
    *,
    config_path: Path | None = None,
) -> BasePdfExtractor:
    cfg = load_extractor_config(config_path)
    brands: dict[str, Any] = cfg.get("brands", {})
    key = ingest_brand.strip().lower()
    if key not in brands:
        raise ValueError(
            f"No extractors.yaml entry for brand {ingest_brand!r}. "
            f"Available: {sorted(brands)}",
        )
    spec = brands[key]
    return TablePdfExtractor(
        brand_key=key,
        pattern_column=spec["pattern_column"],
        invoice_column=spec.get("invoice_column"),
        size_column=spec.get("size_column"),
        invoice_header_keywords=spec.get("invoice_header_keywords"),
        brand_column=spec.get("brand_column"),
        brand_detection=spec.get("brand_detection"),
    )


def extract_tires_from_pdf(
    pdf_path: Path | str,
    ingest_brand: str,
    *,
    config_path: Path | None = None,
) -> list[ExtractedTireRow]:
    path = Path(pdf_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")
    extractor = build_extractor_for_brand(ingest_brand, config_path=config_path)
    return extractor.extract(path, ingest_brand)
