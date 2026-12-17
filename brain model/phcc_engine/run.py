"""Usage: python run.py case.json [--llm]  (history is read from history.db)"""
import json, sys
from pathlib import Path
from engine import open_db, build_record
from reports import render
from llm import summarise

case = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
record = build_record(case, open_db("history.db"))
out = Path("output", Path(sys.argv[1]).stem)
out.mkdir(parents=True, exist_ok=True)
for who in ("doctor", "healthcare worker", "patient"):
    summary = summarise(record, who) if "--llm" in sys.argv else None
    if summary:
        print(who, "summary:", "added" if summary[0] else "left out - " + summary[1])
    (out / (who.replace(" ", "_") + ".html")).write_text(render(record, who, summary), encoding="utf-8")
print("Reports written to", out)
