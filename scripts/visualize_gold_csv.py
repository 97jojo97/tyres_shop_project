"""
Build a self-contained HTML dashboard from gold_tire_priced*.csv (open in a browser).

Usage (repo root):
  python scripts/visualize_gold_csv.py
  python scripts/visualize_gold_csv.py --csv data/exports/gold_tire_priced.csv --out data/exports/gold_dashboard.html
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402


def html_escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _resolve_gold_csv(explicit: Path | None, exports_dir: Path) -> Path:
    if explicit is not None:
        p = explicit if explicit.is_absolute() else ROOT / explicit
        if p.is_file():
            return p
        raise FileNotFoundError(f"CSV not found: {p}")
    for name in (
        "gold_tire_priced.csv",
        "gold_tire_priced_unlocked.csv",
    ):
        cand = exports_dir / name
        if cand.is_file():
            return cand
    raise FileNotFoundError(
        f"No gold CSV in {exports_dir}; run: python scripts/export_warehouse.py",
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="HTML dashboard from gold export CSV")
    ap.add_argument("--csv", default=None, help="Input CSV (default: pick gold_tire_priced*.csv)")
    ap.add_argument("--out", default="data/exports/gold_dashboard.html")
    args = ap.parse_args()

    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    exports = out.parent if out.parent.name == "exports" else ROOT / "data" / "exports"

    try:
        csv_path = _resolve_gold_csv(
            Path(args.csv) if args.csv else None,
            exports if exports.is_dir() else ROOT / "data" / "exports",
        )
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    by_brand = (
        df.groupby("brand", dropna=False)
        .agg(rows=("brand", "count"), avg_cost=("cost", "mean"), avg_invoice=("invoice_price", "mean"))
        .reset_index()
        .sort_values("rows", ascending=False)
    )

    preview = df.head(80).fillna("").to_dict(orient="records")
    columns = [str(c) for c in df.columns.tolist()]

    payload = {
        "meta": {
            "source_csv": str(csv_path.resolve()),
            "rows": len(df),
            "columns": columns,
        },
        "by_brand": by_brand.to_dict(orient="records"),
        "preview": preview,
    }

    json_blob = json.dumps(payload, ensure_ascii=False)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Gold tire export — {payload["meta"]["rows"]} rows</title>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400;0,9..40,600;1,9..40,400&family=Fraunces:opsz,wght@9..144,600&display=swap" rel="stylesheet"/>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root {{
      --bg: #0f1419;
      --card: #1a222c;
      --muted: #8b9aab;
      --text: #e8eef4;
      --accent: #3dd6c6;
      --accent2: #c9a227;
      --border: #2a3544;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: "DM Sans", system-ui, sans-serif; background: var(--bg);
      color: var(--text); min-height: 100vh;
      background-image: radial-gradient(ellipse 120% 80% at 20% -20%, rgba(61,214,198,0.12), transparent),
        radial-gradient(ellipse 80% 60% at 100% 50%, rgba(201,162,39,0.08), transparent);
    }}
    main {{ max-width: 1200px; margin: 0 auto; padding: 2rem 1.5rem 4rem; }}
    h1 {{
      font-family: Fraunces, Georgia, serif; font-weight: 600; font-size: 1.85rem;
      letter-spacing: -0.02em; margin: 0 0 0.25rem;
    }}
    .sub {{ color: var(--muted); font-size: 0.92rem; margin-bottom: 2rem; line-height: 1.5; }}
    .grid {{ display: grid; gap: 1.25rem; grid-template-columns: 1fr 1fr; }}
    @media (max-width: 900px) {{ .grid {{ grid-template-columns: 1fr; }} }}
    .card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 12px;
      padding: 1.25rem 1.35rem;
    }}
    .card h2 {{
      font-family: Fraunces, Georgia, serif; font-size: 1.05rem; margin: 0 0 1rem;
      color: var(--accent);
    }}
    canvas {{ max-height: 320px; }}
    table {{
      width: 100%; border-collapse: collapse; font-size: 0.78rem;
      display: block; overflow-x: auto; white-space: nowrap;
    }}
    th, td {{ border-bottom: 1px solid var(--border); padding: 0.45rem 0.65rem; text-align: left; }}
    th {{ color: var(--muted); font-weight: 600; position: sticky; top: 0; background: var(--card); }}
    tr:hover td {{ background: rgba(61,214,198,0.06); }}
    .pill {{
      display: inline-block; background: rgba(61,214,198,0.15); color: var(--accent);
      padding: 0.2rem 0.55rem; border-radius: 999px; font-size: 0.75rem; margin-right: 0.35rem;
    }}
  </style>
</head>
<body>
  <main>
    <h1>Gold tire pricing</h1>
    <p class="sub">
      <span class="pill">{payload["meta"]["rows"]} rows</span>
      Source: <code style="color:var(--accent2);font-size:0.85em;">{html_escape(str(csv_path))}</code><br/>
      Columns: {html_escape(", ".join(columns))}
    </p>
    <div class="grid">
      <div class="card"><h2>Rows by brand</h2><canvas id="chartRows"></canvas></div>
      <div class="card"><h2>Average cost by brand</h2><canvas id="chartCost"></canvas></div>
    </div>
    <div class="card" style="margin-top:1.25rem;">
      <h2>Preview (first 80 rows)</h2>
      <div id="tableWrap"></div>
    </div>
  </main>
  <script type="application/json" id="payload">{json_blob}</script>
  <script>
    function htmlEscape(s) {{
      const d = document.createElement('div');
      d.textContent = s;
      return d.innerHTML;
    }}
    const data = JSON.parse(document.getElementById('payload').textContent);
    const brands = data.by_brand.map(r => r.brand ?? '(null)');
    const rows = data.by_brand.map(r => r.rows);
    const avgCost = data.by_brand.map(r => r.avg_cost != null ? Number(r.avg_cost.toFixed(2)) : 0);

    const common = {{
      responsive: true,
      maintainAspectRatio: true,
      plugins: {{
        legend: {{ display: false }},
      }},
      scales: {{
        x: {{ ticks: {{ color: '#8b9aab', maxRotation: 45 }}, grid: {{ color: '#2a3544' }} }},
        y: {{ ticks: {{ color: '#8b9aab' }}, grid: {{ color: '#2a3544' }} }},
      }},
    }};

    new Chart(document.getElementById('chartRows'), {{
      type: 'bar',
      data: {{
        labels: brands,
        datasets: [{{
          label: 'Rows',
          data: rows,
          backgroundColor: 'rgba(61, 214, 198, 0.55)',
          borderColor: 'rgba(61, 214, 198, 1)',
          borderWidth: 1,
        }}],
      }},
      options: common,
    }});

    new Chart(document.getElementById('chartCost'), {{
      type: 'bar',
      data: {{
        labels: brands,
        datasets: [{{
          label: 'Avg cost',
          data: avgCost,
          backgroundColor: 'rgba(201, 162, 39, 0.5)',
          borderColor: 'rgba(201, 162, 39, 1)',
          borderWidth: 1,
        }}],
      }},
      options: common,
    }});

    const prev = data.preview;
    if (prev.length) {{
      const cols = Object.keys(prev[0]);
      let th = cols.map(c => '<th>' + htmlEscape(c) + '</th>').join('');
      let tr = prev.map(row =>
        '<tr>' + cols.map(c => '<td>' + htmlEscape(String(row[c])) + '</td>').join('') + '</tr>'
      ).join('');
      document.getElementById('tableWrap').innerHTML = '<table><thead><tr>' + th + '</tr></thead><tbody>' + tr + '</tbody></table>';
    }}
  </script>
</body>
</html>
"""

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
