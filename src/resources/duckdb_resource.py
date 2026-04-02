"""Configurable DuckDB connection for Dagster assets and ops."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dagster import ConfigurableResource


class DuckDBResource(ConfigurableResource):
    """Path defaults to ``data/warehouse.duckdb``; override with ``DUCKDB_PATH`` env."""

    database_path: str = "data/warehouse.duckdb"

    def resolved_path(self) -> str:
        path = os.environ.get("DUCKDB_PATH", self.database_path)
        return str(Path(path).resolve())

    def connect(self) -> Any:
        import duckdb

        resolved = Path(self.resolved_path())
        resolved.parent.mkdir(parents=True, exist_ok=True)
        return duckdb.connect(str(resolved))
