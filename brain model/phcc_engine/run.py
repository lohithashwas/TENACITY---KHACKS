"""Usage: python run.py case.json [--supabase] [--hours=48] [--llm]
case.json gives patient_id, age and consultation. --supabase replaces its results with the live ones."""
import json, sys
from pathlib import Path
from engine import open_db, build_record
from reports import render
from llm import summarise

args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = [a for a in sys.argv[1:] if a.startswith("--")]
case = json.loads(Path(args[0]).read_text(encoding="utf-8"))
try:
    if "--supabase" in flags:
        from supa import fetch_case
        hours = next((int(f.split("=")[1]) for f in flags if f.startswith("--hours=")), 48)
        case = fetch_case(case, hours)
        print("Read", len(case["results"]), "model result(s) from Supabase")
    record = build_record(case, open_db("history.db"))
except (RuntimeError, ValueError) as error:
    sys.exit(f"Could not build the reports: {error}")
out = Path("output", "latest")
out.mkdir(parents=True, exist_ok=True)
for who in ("doctor", "healthcare worker", "patient"):
    summary = summarise(record, who) if "--llm" in flags else None
    if summary:
        print(who, "summary:", "added" if summary[0] else "left out - " + summary[1])
    (out / (who.replace(" ", "_") + ".html")).write_text(render(record, who, summary), encoding="utf-8")
print("Reports written to", out)
