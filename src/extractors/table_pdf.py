"""Table-based PDF extraction using pdfplumber (supplier price lists)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.extractors.base import BasePdfExtractor, ExtractedTireRow
from src.extractors.normalize import (
    norm_header,
    parse_invoice_price,
    parse_size_from_text,
    rim_from_size,
)


class TablePdfExtractor(BasePdfExtractor):
    """
    Heuristic grid extractor: finds tables, locates header row, maps pattern + invoice
    columns from config; optional dedicated size column or regex across row cells.
    """

    def __init__(
        self,
        brand_key: str,
        pattern_column: str,
        invoice_column: str | None,
        *,
        size_column: str | None = None,
        invoice_header_keywords: list[str] | None = None,
        brand_column: str | None = None,
        brand_detection: dict[str, Any] | None = None,
    ) -> None:
        self.brand_key = brand_key
        self.pattern_column = pattern_column
        self.invoice_column = invoice_column
        self.size_column = size_column
        self.brand_column = brand_column
        self.brand_detection = brand_detection
        self.invoice_header_keywords = invoice_header_keywords or [
            "invoice",
            "price",
            "nett",
            "net",
            "list",
            "dealer",
            "wd",
            "unit",
        ]

    def extract(self, pdf_path: Path, ingest_brand: str) -> list[ExtractedTireRow]:
        rows: list[ExtractedTireRow] = []
        pattern_key = norm_header(self.pattern_column)
        size_key = norm_header(self.size_column) if self.size_column else None
        invoice_key = norm_header(self.invoice_column) if self.invoice_column else None
        brand_col_key = norm_header(self.brand_column) if self.brand_column else None

        import pdfplumber

        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                tables = page.extract_tables() or []
                for table in tables:
                    if not table or len(table) < 2:
                        continue
                    found = self._find_header(
                        table, pattern_key, size_key, invoice_key, brand_col_key
                    )
                    if found is None:
                        continue
                    header_idx, col_map = found
                    for raw in table[header_idx + 1 :]:
                        if not raw or not any(c is not None and str(c).strip() for c in raw):
                            continue
                        row = self._row_to_extracted(raw, col_map, ingest_brand, page_num)
                        if row:
                            rows.append(row)
        return rows

    def _find_header(
        self,
        table: list[list[Any]],
        pattern_key: str,
        size_key: str | None,
        invoice_key: str | None,
        brand_col_key: str | None,
    ) -> tuple[int, dict[str, int]] | None:
        scan = min(20, len(table))
        for i in range(scan):
            row = table[i]
            if not row:
                continue
            headers = [norm_header(c) for c in row]
            col_map: dict[str, int] = {}
            for j, h in enumerate(headers):
                if h and pattern_key and h == pattern_key:
                    col_map["pattern"] = j
                if size_key and h == size_key:
                    col_map["size"] = j
                if invoice_key and h == invoice_key:
                    col_map["invoice"] = j

            if "pattern" not in col_map:
                for j, h in enumerate(headers):
                    if pattern_key and pattern_key in h and "pattern" not in col_map:
                        col_map["pattern"] = j

            if "invoice" not in col_map:
                for j, h in enumerate(headers):
                    if not h:
                        continue
                    if invoice_key and invoice_key in h:
                        col_map["invoice"] = j
                        break
                    if any(kw in h for kw in self.invoice_header_keywords):
                        col_map["invoice"] = j
                        break

            if "pattern" not in col_map or "invoice" not in col_map:
                continue
            if size_key and "size" not in col_map:
                for j, h in enumerate(headers):
                    if h == size_key:
                        col_map["size"] = j
                        break
            if brand_col_key:
                for j, h in enumerate(headers):
                    if h and (h == brand_col_key or brand_col_key in h):
                        col_map["brand_cell"] = j
                        break
            return (i, col_map)
        return None

    def _row_to_extracted(
        self,
        raw: list[Any],
        col_map: dict[str, int],
        ingest_brand: str,
        page_num: int,
    ) -> ExtractedTireRow | None:
        def cell(name: str) -> str:
            idx = col_map.get(name)
            if idx is None or idx >= len(raw):
                return ""
            return str(raw[idx] or "").strip()

        pattern = cell("pattern")
        if not pattern:
            return None

        size_raw = ""
        if "size" in col_map:
            size_raw = parse_size_from_text(cell("size")) or cell("size").upper().replace(" ", "")
        if not size_raw:
            for part in raw:
                t = str(part or "")
                hit = parse_size_from_text(t)
                if hit:
                    size_raw = hit
                    break
        if not size_raw:
            line = " ".join(str(c or "") for c in raw)
            hit = parse_size_from_text(line)
            if hit:
                size_raw = hit

        if not size_raw:
            return None

        rim = rim_from_size(size_raw)
        inv = parse_invoice_price(raw[col_map["invoice"]] if col_map["invoice"] < len(raw) else None)

        row_brand = self._resolve_row_brand(raw, col_map, pattern, ingest_brand)

        payload = {
            "page": page_num,
            "cells": [str(c) if c is not None else "" for c in raw],
        }
        return ExtractedTireRow(
            rim_inches=rim,
            size_raw=size_raw,
            brand=row_brand,
            pattern=pattern,
            invoice_price=inv,
            raw_row=payload,
        )

    def _resolve_row_brand(
        self,
        raw: list[Any],
        col_map: dict[str, int],
        pattern: str,
        ingest_brand: str,
    ) -> str:
        if "brand_cell" in col_map:
            idx = col_map["brand_cell"]
            if idx < len(raw):
                cell_brand = str(raw[idx] or "").strip()
                if cell_brand:
                    return _normalize_brand_label(cell_brand)

        if self.brand_detection and self.brand_detection.get("method") == "substring_in_row":
            line = f"{pattern} {' '.join(str(c or '') for c in raw)}"
            lower = line.lower()
            for rule in self.brand_detection.get("rules") or ():
                matched = str(rule.get("match", "")).lower()
                if matched and matched in lower:
                    return str(rule.get("brand", "")).strip() or _title_brand(ingest_brand)
            default = self.brand_detection.get("default_brand")
            if default:
                return str(default).strip()
            return _title_brand(ingest_brand)

        return _title_brand(ingest_brand)


def _title_brand(ingest_key: str) -> str:
    key = ingest_key.strip().lower()
    aliases = {
        "hankook": "Hankook",
        "laufenn": "Laufenn",
        "michelin": "Michelin",
        "continental": "Continental",
        "hankook_laufenn": "Hankook",
    }
    return aliases.get(key, ingest_key.strip().title())


def _normalize_brand_label(cell_brand: str) -> str:
    s = cell_brand.strip()
    low = s.lower()
    if "laufenn" in low:
        return "Laufenn"
    if "hankook" in low:
        return "Hankook"
    if low == "michelin":
        return "Michelin"
    if low == "continental":
        return "Continental"
    return s[:1].upper() + s[1:] if s else s
