"""
run_all.py

Runs the entire project end-to-end, in the order the task brief specifies:
  1. generate sample data (the sources)
  2. draw the lineage diagram
  3. run the ETL pipeline (clean, transform, aggregate -> final_report.csv)
  4. validate lineage by tracing one real metric end-to-end
  5. build the demoable dashboard (png + html)

Usage:
    python3 run_all.py
"""

import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent

STEPS = [
    ("Generating sample data sources", "scripts/01_generate_sample_data.py"),
    ("Drawing the lineage diagram", "diagram/generate_lineage_diagram.py"),
    ("Running the ETL pipeline", "scripts/02_etl_pipeline.py"),
    ("Validating lineage (end-to-end metric trace)", "scripts/03_validate_lineage.py"),
    ("Building the dashboard", "scripts/04_dashboard.py"),
]

for title, script in STEPS:
    print("\n" + "=" * 70)
    print(f"STEP: {title}  ({script})")
    print("=" * 70)
    result = subprocess.run([sys.executable, str(BASE / script)], cwd=str(BASE))
    if result.returncode != 0:
        print(f"\n!! Step failed: {script} (exit code {result.returncode})")
        sys.exit(result.returncode)

print("\n" + "=" * 70)
print("ALL STEPS COMPLETE")
print("=" * 70)
print("Deliverables:")
print("  - Lineage diagram:   diagram/lineage_diagram.png (+ .svg, .gv)")
print("  - Source-of-truth doc: docs/data_lineage.md")
print("  - Live demo dashboard: dashboard_output/dashboard.html (open in a browser)")
print("  - Final report data:   data/processed/final_report.csv")
print("  - Validation proof:    data/processed/lineage_trace_result.csv")
