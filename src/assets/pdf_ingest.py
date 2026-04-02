"""Ingest supplier PDFs into bronze + silver staging."""

from pathlib import Path

from dagster import AssetExecutionContext, Config, asset

from src.assets.database import duckdb_schemas_initialized
from src.db.schema import init_database
from src.pipeline.pdf_to_staging import ingest_pdf_to_staging
from src.resources.duckdb_resource import DuckDBResource


class PdfIngestConfig(Config):
    """Absolute or repo-relative path to a price PDF; brand must match ``config/extractors.yaml``."""

    pdf_path: str
    ingest_brand: str


@asset(
    deps=[duckdb_schemas_initialized],
    group_name="ingestion",
    output_required=False,
)
def tire_catalog_from_pdf(
    context: AssetExecutionContext,
    config: PdfIngestConfig,
    duckdb: DuckDBResource,
) -> None:
    pdf_path = Path(config.pdf_path).expanduser()
    if not pdf_path.is_absolute():
        # Resolve relative to current working directory (repo root in Dagster)
        pdf_path = Path.cwd() / pdf_path
    pdf_path = pdf_path.resolve()

    run_id = context.dagster_run.run_id
    conn = duckdb.connect()
    try:
        init_database(conn)
        n = ingest_pdf_to_staging(conn, pdf_path, config.ingest_brand, run_id)
        context.log.info("Extracted %s tire rows from %s", n, pdf_path)
    finally:
        conn.close()
