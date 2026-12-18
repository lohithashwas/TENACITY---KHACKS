"""Builds one verified case record. No language model: every statement is traceable."""
import json, sqlite3
from insight import build as build_insights
from datetime import date
from pathlib import Path

KB = json.loads((Path(__file__).parent / "knowledge.json").read_text(encoding="utf-8"))
MODELS = {"tongue": 21, "skin": 22, "burn_injury": 3, "wound": 5, "retina": 5, "external_eye": 4}
NORMAL = {"jiankangshe", "Unknown Normal", "no_wound", "No DR", "normal"}
FLOOR = 50  # display threshold only, NOT clinically validated

def open_db(path=":memory:"):
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS records(patient_id TEXT NOT NULL,
      category TEXT CHECK(category IN ('symptom','diagnosis','medication','report','allergy','vital')),
      name TEXT NOT NULL, value TEXT, recorded_on TEXT, status TEXT, source TEXT)""")
    return db

def history(db, pid, exam_date):
    cur = db.execute("SELECT category,name,value,recorded_on,status,source FROM records "
        "WHERE patient_id=? AND (recorded_on IS NULL OR recorded_on<=?) "
        "ORDER BY recorded_on IS NULL, recorded_on", (pid, exam_date))
    keys = [c[0] for c in cur.description]
    return [dict(zip(keys, row)) for row in cur]

def validate(case):
    for key in ("patient_id", "exam_date"):
        if not case.get(key):
            raise ValueError(f"missing {key}")
    if "results" not in case or (
        not case["results"]
        and not case.get("pending_images")
        and not case.get("interview")
        and not case.get("vitals")
    ):
        raise ValueError("missing results")
    date.fromisoformat(case["exam_date"])
    for model, result in case["results"].items():
        if model not in MODELS:
            raise ValueError(f"unknown model {model}")
        if not result.get("scores"):
            raise ValueError(f"{model}: no scores")
        for label, s in result["scores"].items():
            if not isinstance(s, (int, float)) or not 0 <= s <= 100:
                raise ValueError(f"{model}/{label}: score must be 0-100")

def matches(term, name):
    """Skip negated entries, and family history unless that is the factor."""
    name = name.lower()
    if name.startswith(("no ", "not ", "pre-", "prediabet", "ruled out")):
        return False
    if "family history" in name and "family history" not in term:
        return False
    return term in name

def check_factor(terms, consult, hist):
    """present (with evidence) / denied / not recorded"""
    reported = consult.get("factors", {})
    evidence = [f"{h['category']}: {h['name']} ({h['recorded_on'] or 'date unknown'}, "
                f"status {h['status'] or 'unknown'}, {h['source'] or 'source unknown'})"
                for h in hist if h["category"] != "allergy" or "allergy" in terms
                if any(matches(t, h["name"]) for t in terms) or (h["category"] == "allergy" and "allergy" in terms)]
    said = [reported[t] for t in terms if t in reported]
    if True in said:
        evidence.append("reported at this consultation")
    if evidence:
        return {"state": "present", "evidence": evidence, "conflict": False in said}
    return {"state": "denied" if False in said else "not recorded", "evidence": [], "conflict": False}

def explain(model, label, case, hist):
    for topic in KB.values():
        if label.lower() not in [l.lower() for l in topic["labels"].get(model, [])]:
            continue
        consult = case.get("consultation", {})
        factors = {n: check_factor(t, consult, hist) for n, t in topic["factors"].items()}
        age = case.get("age")
        if "min_age" in topic:
            state = "not recorded" if age is None else ("present" if age >= topic["min_age"] else "denied")
            factors = {f"Age {topic['min_age']} or over": {"state": state, "conflict": False,
                       "evidence": [f"age {age}"] if state == "present" else []}, **factors}
        return {**{k: topic[k] for k in ("fact", "authority", "url", "checked")}, "factors": factors}
    return None

def build_record(case, db):
    validate(case)
    hist = history(db, case["patient_id"], case["exam_date"])
    findings, alerts, missing = [], [], []
    signs = {s.lower() for s in case.get("consultation", {}).get("symptoms", [])}
    pending_images = case.get("pending_images") or {}
    for model in MODELS:
        result = case["results"].get(model)
        if not result:
            if model not in pending_images:
                missing.append(f"No {model} examination")
            continue
        scores = result["scores"]
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        label, score = ranked[0]
        if len(scores) != MODELS[model] and not result.get("partial"):
            missing.append(f"{model}: received {len(scores)} of {MODELS[model]} class scores")
        image = result.get("image")
        if not image or not Path(image).is_file():
            missing.append(f"{model}: original image unavailable")
            image = None
        flagged = label.lower() not in {n.lower() for n in NORMAL} and score >= FLOOR
        info = None
        if flagged and model != "tongue":
            info = explain(model, label, case, hist)
            if not info:
                missing.append(f"{model}/{label}: no sourced medical knowledge yet")
        findings.append({"model": model, "top": label, "score": score, "flagged": flagged,
                         "all_scores": ranked, "image": image, "explanation": info, "source": result.get("source")})
        if flagged and label == "conjunctivitis":
            w = KB["conjunctivitis"]["warnings"]
            hit = sorted(signs & set(w["signs"]))
            if hit:
                alerts.append({"text": "See a doctor: " + ", ".join(hit), "url": w["url"]})
    missing += case.get("notes", [])
    if case.get("age") is None: missing.append("Age not recorded")
    if not hist: missing.append("No previous history found")
    record = {"patient_id": case["patient_id"], "exam_date": case["exam_date"],
            "complaints": sorted(signs), "history": hist, "findings": findings,
            "pending_images": case.get("pending_images") or {},
            "alerts": alerts, "missing": missing, "vitals": case.get("vitals") or {},
            "interview": case.get("interview"), "anchor_time": case.get("anchor_time")}
    record.update(build_insights(record))
    return record
