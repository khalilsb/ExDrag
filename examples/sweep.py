"""After installation run python -m examples.sweep from the project directory."""
from pathlib import Path
import csv
from exdrag import load_case
from exdrag.study import sweep

root = Path(__file__).resolve().parents[1]
model = load_case(root / "cases" / "example_case.yaml")
rows = sweep(model, "panel_01_aft", "signed_height_m", [-i/10000 for i in range(1, 11)])
output = root / "results" / "lap_sensitivity.csv"
output.parent.mkdir(exist_ok=True)
with output.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
for row in rows:
    print(f"{-1000*row['value']:.1f} mm    {row['feature_counts']:.6f} counts")
