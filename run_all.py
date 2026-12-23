"""Rebuild everything, from the public source files to both dashboards."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ([sys.executable, "pipeline/extract.py"], "."),
    (["dbt", "build", "--profiles-dir", "."], "dbt"),
    ([sys.executable, "analysis/analyze.py"], "."),
    ([sys.executable, "pipeline/export_bi.py"], "."),
    ([sys.executable, "powerbi/build_report.py"], "."),
    ([sys.executable, "tableau/build_workbook.py"], "."),
    ([sys.executable, "-m", "pytest", "-q"], "."),
]
for command, folder in STEPS:
    print("\n>", " ".join(Path(c).name if c == sys.executable else c for c in command), flush=True)
    subprocess.run(command, cwd=ROOT / folder, check=True)
