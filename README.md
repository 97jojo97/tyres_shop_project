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

## Sample output (`gold.tire_priced`)

Showing the **final gold table** helps recruiters see the end-to-end contract: same columns for every brand, plus **versioned** pricing rules and a **compute timestamp** for auditability. The screenshot below uses **redaction on money columns** so you can share structure and workflow without publishing real supplier or customer prices—that is a sensible default for a public portfolio.

![Sample rows from gold.tire_priced (Continental SKUs; invoice and channel prices redacted)](docs/images/gold_tire_priced_sample.png)

### How this view is produced from storage

All rows are served from the local **DuckDB** warehouse file `data/warehouse.duckdb` (gitignored). After PDFs are ingested and `silver.tire_master` is updated, the pipeline **rebuilds** `gold.tire_priced` in Python (`src/pipeline/gold_refresh.py`): it reads each **active** master row, runs `pricing_engine.price_row` using `config/pricing_config.yaml`, and inserts the result with **`pricing_config_version`** and **`computed_at`**.

You can inspect the same data in any of these ways:

1. **SQL (DuckDB CLI or any JDBC/ODBC client)** — connect to `data/warehouse.duckdb`, then for example:

   ```sql
   SELECT priced_id, master_id, rim_inches, size_raw, brand, pattern,
          invoice_price, cost, workshop, retail, tyres_shop,
          pricing_config_version, computed_at
   FROM gold.tire_priced
   WHERE brand = 'Continental' AND rim_inches >= 22
   ORDER BY master_id
   LIMIT 50;
   ```

2. **CSV export** — run `python scripts/export_warehouse.py` after a pipeline run; open `data/exports/gold_tire_priced.csv` (or use `scripts/visualize_gold_csv.py` for a quick HTML preview).

The UI in the screenshot is a typical SQL grid (e.g. DBeaver) pointed at the same table—only the query and connection string differ from the commands above.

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

