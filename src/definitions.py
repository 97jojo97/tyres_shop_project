"""Dagster entrypoint — assets added phase by phase."""

from dagster import Definitions

from src.assets.database import duckdb_schemas_initialized
from src.assets.gold_pricing import tire_priced_gold
from src.assets.merge_master import tire_master_merged_from_staging
from src.assets.pdf_ingest import tire_catalog_from_pdf
from src.resources.duckdb_resource import DuckDBResource

defs = Definitions(
    assets=[
        duckdb_schemas_initialized,
        tire_catalog_from_pdf,
        tire_master_merged_from_staging,
        tire_priced_gold,
    ],
    resources={
        "duckdb": DuckDBResource(),
    },
)
