"""Build gold.tire_priced from active master + pricing_config.yaml."""

from pathlib import Path

from dagster import AssetExecutionContext, Config, asset

from src.assets.merge_master import tire_master_merged_from_staging
from src.db.schema import init_database
from src.pipeline.gold_refresh import refresh_gold_tire_priced
from src.resources.duckdb_resource import DuckDBResource


class GoldPricingConfig(Config):
    """Optional path to a pricing YAML (defaults to repo ``config/pricing_config.yaml``)."""

    pricing_config_path: str = ""


@asset(
    deps=[tire_master_merged_from_staging],
    group_name="gold",
    output_required=False,
)
def tire_priced_gold(
    context: AssetExecutionContext,
    config: GoldPricingConfig,
    duckdb: DuckDBResource,
) -> None:
    raw = (config.pricing_config_path or "").strip()
    p: Path | None = Path(Path.cwd() / raw) if raw else None
    if p is not None:
        p = p.resolve()
    conn = duckdb.connect()
    try:
        init_database(conn)
        n = refresh_gold_tire_priced(conn, pricing_yaml=p)
        context.log.info("Gold tire_priced rows: %s", n)
    finally:
        conn.close()
