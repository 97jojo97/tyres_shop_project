"""Base types for PDF extractors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ExtractedTireRow:
    """One standardized tire line after PDF + ingest metadata."""

    rim_inches: float | None
    size_raw: str
    brand: str
    pattern: str
    invoice_price: float | None
    raw_row: dict[str, Any] = field(default_factory=dict)


class BasePdfExtractor(ABC):
    """Per-layout PDF parser — subclass or use TablePdfExtractor."""

    @abstractmethod
    def extract(self, pdf_path: Path, ingest_brand: str) -> list[ExtractedTireRow]:
        raise NotImplementedError
