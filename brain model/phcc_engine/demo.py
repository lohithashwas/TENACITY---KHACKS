from pathlib import Path
from engine import open_db, build_record
from reports import render

db = open_db()  # made-up patient
db.executemany("INSERT INTO records VALUES(?,?,?,?,?,?,?)", [
    ("DEMO-1", "diagnosis", "Type 2 diabetes", None, "2018-03-10", "active", "clinic record"),
    ("DEMO-1", "diagnosis", "Hypertension", None, "2021-07-02", "active", "clinic record")])
case = {"patient_id": "DEMO-1", "age": 58, "exam_date": "2026-12-18",
        "consultation": {"symptoms": ["blurred vision"], "factors": {"smoking": False}},
        "results": {"retina": {"scores": {"No DR": 8, "Mild DR": 22, "Moderate DR": 81, "Severe DR": 30, "Proliferative DR": 6}},
                    "external_eye": {"scores": {"cataract": 74, "conjunctivitis": 12, "eyelid": 5, "normal": 20}}}}
record = build_record(case, db)
Path("output").mkdir(exist_ok=True)
for who in ("doctor", "healthcare worker", "patient"):
    Path("output", who.replace(" ", "_") + ".html").write_text(render(record, who), encoding="utf-8")
print("Reports written to output/")
