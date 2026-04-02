"""Load extractor YAML."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "extractors.yaml"


def load_extractor_config(path: Path | None = None) -> dict[str, Any]:
    p = path or _DEFAULT_PATH
    with open(p, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if "brands" not in data:
        raise ValueError("extractors.yaml must define top-level 'brands'")
    return data
