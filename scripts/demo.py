"""Compact offline walkthrough, with no dependency installation or credentials."""
from pathlib import Path
import json
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"src"))

from tarka import solve

request=json.loads((root/"examples/task.json").read_text(encoding="utf-8"))
report=solve(request)
print("TARKA AI  /  Decision review  /  Fictional example\n")
print(report["objective"])
print("Monthly limit in INR",report["trace"][0]["result"]["x"])
for attempt in report["trace"][1]["attempts"]:
    print("Route search",attempt["algorithm"],"|",attempt["status"])
outcome=report["trace"][-1]["result"]
for row in outcome["validation"]:
    print(row["id"],"|",row["status"],"|",outcome["ranking"].get(row["id"],", ".join(row["violations"])))
print("Selected",", ".join(outcome["selected"]))
for trial in outcome["sensitivity"]:
    if trial["leaders"]!=outcome["selected"]:
        print("If",trial["criterion"],"weight is multiplied by",trial["factor"],"the leaders are",", ".join(trial["leaders"]))
print("\nTo change the budget and priorities, edit examples/task.json.")
