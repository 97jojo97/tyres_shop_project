# Tire Pricing Medallion Pipeline

This project automates a real operational pain point in tire distribution from a Malaysia tyres shop: supplier price lists arrive as PDFs with inconsistent table layouts, and every new release requires manual checking, phase-in/phase-out updates, and repeated rule-based price recalculation.

The pipeline standardizes multi-brand PDF inputs into a medallion model (`bronze` -> `silver` -> `gold`) and computes channel prices (`cost`, `workshop`, `retail`, `tyres_shop`) from configurable business rules.

## Why this exists

A tire shop receives periodic invoice PDFs from different brands (for example Michelin, Continental, Hankook/Laufenn). Historically, updates were handled manually in spreadsheets:

- Compare new PDFs line-by-line against existing SKUs
- Track which items are phased in / phased out
- Recalculate multiple pricing channels per SKU
- Re-verify formulas every pricing cycle

This project reduces that cycle to a repeatable data workflow with auditable transformations.

## What it does

- Ingests supplier PDFs into `bronze.raw_pdf_extractions`
- Standardizes rows into `silver.tire_staging`
- Merges to `silver.tire_master` with phase-in/phase-out logic
- Rebuilds `gold.tire_priced` using YAML-driven pricing rules
- Exports review CSVs for business users
- Optionally merges source PDFs into one review bundle

## Architecture

- **Orchestration:** Dagster
- **Warehouse:** DuckDB (`data/warehouse.duckdb`)
- **Extraction config:** `config/extractors.yaml`
- **Pricing rules:** `config/pricing_config.yaml`
- **Core scripts:** `scripts/run_local_pipeline.py`, `scripts/export_warehouse.py`

### Medallion layers

- **Bronze**: raw extraction payload + source metadata
- **Silver**: normalized tire master keys (`brand`, `size_raw`, `pattern`) and invoice price
- **Gold**: computed channel pricing for downstream sales workflows

## Project structure

```text
config/
  extractors.yaml
  pricing_config.yaml
  examples/
data/
  raw_pdfs/
  exports/
scripts/
  run_local_pipeline.py
  export_warehouse.py
  merge_supplier_pdfs.py
  visualize_gold_csv.py
src/
  assets/
  db/
  extractors/
  pipeline/
  resources/
  transformations/
```

## Quick start

1. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

2. Put supplier PDFs under:

```text
data/raw_pdfs/michelin/
data/raw_pdfs/continental/
data/raw_pdfs/hankook/   # or hancook/
```

3. Run end-to-end batch processing:

```bash
python scripts/run_local_pipeline.py --ingest-supplier-folders --merge-supplier-pdfs --export
```

4. Optional dashboard view:

```bash
python scripts/visualize_gold_csv.py
```

Open `data/exports/gold_dashboard.html` in your browser.

## Configuration-first pricing

Pricing behavior is intentionally externalized:

- Header mapping and extraction behavior are in `config/extractors.yaml`
- Formula constants and brand-specific rule branches are in `config/pricing_config.yaml`

This lets pricing policy evolve without rewriting core pipeline code.

## Notes for publishing

- Source PDFs, DuckDB files, and export CSVs are treated as local artifacts (see `.gitignore`).
- If files are open in Excel during export, the exporter writes `*_unlocked.csv` fallback files.

