"""Bronze / silver / gold DDL for the tire medallion pipeline."""

from __future__ import annotations

from typing import Any

# Use sequences (works on older DuckDB); avoid GENERATED IDENTITY for compatibility.
DDL_STATEMENTS: tuple[str, ...] = (
    "CREATE SCHEMA IF NOT EXISTS bronze;",
    "CREATE SCHEMA IF NOT EXISTS silver;",
    "CREATE SCHEMA IF NOT EXISTS gold;",
    "CREATE SEQUENCE IF NOT EXISTS seq_bronze_raw_pdf_extractions;",
    """
    CREATE TABLE IF NOT EXISTS bronze.raw_pdf_extractions (
        id BIGINT PRIMARY KEY DEFAULT nextval('seq_bronze_raw_pdf_extractions'),
        source_file VARCHAR NOT NULL,
        ingest_brand VARCHAR NOT NULL,
        run_id VARCHAR,
        page_number INTEGER,
        raw_payload VARCHAR,
        extracted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    "CREATE SEQUENCE IF NOT EXISTS seq_silver_tire_staging;",
    """
    CREATE TABLE IF NOT EXISTS silver.tire_staging (
        staging_id BIGINT PRIMARY KEY DEFAULT nextval('seq_silver_tire_staging'),
        run_id VARCHAR NOT NULL,
        source_path VARCHAR NOT NULL,
        rim_inches DOUBLE,
        size_raw VARCHAR NOT NULL,
        brand VARCHAR NOT NULL,
        pattern VARCHAR NOT NULL,
        invoice_price DOUBLE,
        loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    "CREATE SEQUENCE IF NOT EXISTS seq_silver_tire_master;",
    """
    CREATE TABLE IF NOT EXISTS silver.tire_master (
        master_id BIGINT PRIMARY KEY DEFAULT nextval('seq_silver_tire_master'),
        rim_inches DOUBLE,
        size_raw VARCHAR NOT NULL,
        brand VARCHAR NOT NULL,
        pattern VARCHAR NOT NULL,
        invoice_price DOUBLE,
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        phased_out_at TIMESTAMP,
        last_seen_run_id VARCHAR,
        first_seen_run_id VARCHAR,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (brand, size_raw, pattern)
    );
    """,
    "CREATE SEQUENCE IF NOT EXISTS seq_gold_tire_priced;",
    """
    CREATE TABLE IF NOT EXISTS gold.tire_priced (
        priced_id BIGINT PRIMARY KEY DEFAULT nextval('seq_gold_tire_priced'),
        master_id BIGINT NOT NULL,
        rim_inches DOUBLE,
        size_raw VARCHAR NOT NULL,
        brand VARCHAR NOT NULL,
        pattern VARCHAR NOT NULL,
        invoice_price DOUBLE,
        cost DOUBLE,
        workshop DOUBLE,
        retail DOUBLE,
        tyres_shop DOUBLE,
        pricing_config_version VARCHAR,
        computed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
)


def init_database(conn: Any) -> None:
    """Create schemas and tables if they do not exist (idempotent)."""
    for stmt in DDL_STATEMENTS:
        conn.execute(stmt.strip())
