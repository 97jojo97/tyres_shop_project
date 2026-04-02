"""Database lifecycle assets."""

from dagster import AssetExecutionContext, asset

from src.db.schema import init_database
from src.resources.duckdb_resource import DuckDBResource


@asset(
    group_name="warehouse",
    output_required=False,
    description="Creates bronze/silver/gold schemas and tables in DuckDB if missing.",
)
def duckdb_schemas_initialized(
    context: AssetExecutionContext,
    duckdb: DuckDBResource,
) -> None:
    conn = duckdb.connect()
    try:
        init_database(conn)
        context.log.info("DuckDB ready at %s", duckdb.resolved_path())
    finally:
        conn.close()
