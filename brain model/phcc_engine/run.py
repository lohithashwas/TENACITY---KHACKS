"""Usage: python run.py case.json [--supabase] [--hours=48] [--window=120] [--age=NN] [--llm]
case.json is the demo patient. --supabase ignores its patient details and reads everything live:
images/results from the image project, vitals and interview from the patient project."""
import json, sys, uuid
from pathlib import Path
from engine import open_db, build_record
from reports import REPORT_FILES, render
from llm import summarise

args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = [a for a in sys.argv[1:] if a.startswith("--")]
def flag(name, default):
    return next((int(f.split("=")[1]) for f in flags if f.startswith(f"--{name}=")), default)

def sflag(name, default=None):
    return next((f.split("=", 1)[1] for f in flags if f.startswith(f"--{name}=")), default)

def _aadhaar_login_id():
    login_json = Path(__file__).resolve().parents[2] / "feedback" / "phcc_guidance_v7_ecg" / "phcc_guidance" / "data" / "aadhaar_login.json"
    if login_json.is_file():
        try:
            d = json.loads(login_json.read_text(encoding="utf-8"))
            return str(d.get("masked_aadhaar") or d.get("patient_id") or "").strip() or None
        except Exception:
            pass
    return None

case = json.loads(Path(args[0]).read_text(encoding="utf-8"))
try:
    if "--supabase" in flags:
        import supa, vitals
        supa.load_env()
        pid = sflag("patient") or _aadhaar_login_id()
        base = {"patient_id": pid, **({"age": flag("age", 0)} if flag("age", 0) else {})}
        case = supa.fetch_case(base, flag("hours", 48))
        print("Read", len(case["results"]), "model result(s) from the image database")
        case = vitals.add_patient_data(case, flag("window", 120))
        print("Read", len(case.get("vitals", {})), "vitals table(s); interview:", "found" if case.get("interview") else "none")
    record = build_record(case, open_db("history.db"))
    record["report_id"] = str(uuid.uuid4())
except (RuntimeError, ValueError) as error:
    sys.exit(f"Could not build the reports: {error}")

out = Path("output", "latest")
out.mkdir(parents=True, exist_ok=True)
htmls = {}
for who in ("doctor", "healthcare worker", "patient"):
    summary = summarise(record, who) if "--llm" in flags else None
    if summary:
        print(who, "summary:", "added" if summary[0] else "left out - " + summary[1])
    html = render(record, who, summary)
    htmls[who] = html
    (out / REPORT_FILES[who]).write_text(html, encoding="utf-8")

print(f"Condition level: {record.get('condition_level', 'non_critical').upper()}")
print("Reports written to", out)

if "--supabase" in flags:
    import vitals
    saved = vitals.save_report_to_supabase(record, htmls)
    print("Supabase report store:", saved.get("status"), saved.get("error") or saved.get("table", ""))
