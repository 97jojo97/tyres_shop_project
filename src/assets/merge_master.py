"""Merge staging run into tire_master (phase-in / update / phase-out)."""

from dagster import AssetExecutionContext, Config, asset

from src.assets.database import duckdb_schemas_initialized
from src.db.schema import init_database
from src.resources.duckdb_resource import DuckDBResource
from src.transformations.merge_phase import merge_staging_run_into_master


class MergeStagingConfig(Config):
    """``run_id`` from the Dagster run that loaded ``tire_catalog_from_pdf`` (see run logs)."""

    run_id: str


@asset(
    deps=[duckdb_schemas_initialized],
    group_name="silver",
    output_required=False,
)
def tire_master_merged_from_staging(
    context: AssetExecutionContext,
    config: MergeStagingConfig,
    duckdb: DuckDBResource,
) -> None:
    conn = duckdb.connect()
    try:
        init_database(conn)
        stats = merge_staging_run_into_master(conn, config.run_id)
        context.log.info("Merge %s: %s", config.run_id, stats)
    finally:
        conn.close()
