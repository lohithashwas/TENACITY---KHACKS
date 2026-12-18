"""Reads vitals and the patient interview from the patient Supabase project. Read only; no admin key."""
import json, os, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from supa import parse_ts, same_person

TABLES = {"temperature": ("Temperature", "created_at"), "band": ("band_data", "created_at"),
          "bp": ("bp", "created_at"), "glucose": ("glucose", "datetime")}

def rest(path):
    key = os.environ["VITALS_KEY"]
    headers = {"apikey": key}
    if key.startswith("eyJ"):
        headers["Authorization"] = "Bearer " + key
    try:
        request = urllib.request.Request(os.environ["VITALS_URL"].rstrip("/") + path, headers=headers)
        with urllib.request.urlopen(request, timeout=30) as reply:
            return json.load(reply)
    except urllib.error.HTTPError as err:
        err.close()
        raise RuntimeError(f"HTTP {err.code}") from None
    except urllib.error.URLError as err:
        raise RuntimeError(f"cannot reach server ({err.reason})") from None

def explain(err):
    return str(err) + (" - this key may not be allowed to read it; add a read policy in Supabase"
                       if "401" in str(err) or "403" in str(err) else "")

def fetch_rows(table, tcol):
    name = urllib.parse.quote(table, safe="")
    try:
        return rest(f"/rest/v1/{name}?select=*&order={tcol}.desc&limit=200"), tcol
    except RuntimeError as err:
        if "400" not in str(err):
            raise
    return rest(f"/rest/v1/{name}?select=*&limit=1000"), None  # table has no such time column

def pick(rows, tcol, anchor, window):
    if not rows:
        return None
    if not tcol:
        return {"row": rows[-1], "time": None, "gap_min": None, "matched": None}
    stamped = [(parse_ts(str(r[tcol])), r) for r in rows if r.get(tcol)]
    when, row = min(stamped, key=lambda x: abs(x[0] - anchor))
    matched = abs((when - anchor).total_seconds()) / 60 <= window
    if not matched:
        when, row = max(stamped, key=lambda x: x[0])
    return {"row": row, "time": when.isoformat(), "matched": matched,
            "gap_min": round(abs((when - anchor).total_seconds()) / 60)}

def interview(patient_id=None):
    target_pid = str(patient_id or "").strip()
    if target_pid.upper() == "UNKNOWN":
        target_pid = ""
    if target_pid:
        recent = rest("/rest/v1/conversation_messages?select=*&order=created_at.desc&limit=100")
        match = next((r for r in recent if same_person(r.get("patient_id"), target_pid)), None)
        if not match:
            return None
        iid = match["interview_id"]
    else:
        latest = rest("/rest/v1/conversation_messages?select=*&order=created_at.desc&limit=1")
        if not latest:
            return None
        iid = latest[0]["interview_id"]
    turns = rest("/rest/v1/conversation_messages?select=*&order=turn_index.asc&interview_id=eq."
                 + urllib.parse.quote(iid, safe=""))
    cats, exams = [], []
    for t in turns:
        cats += [c for c in t.get("matched_categories") or [] if c not in cats]
        exams += [c for c in t.get("recommended_exams") or [] if c not in exams]
    stamps = [parse_ts(t.get("answered_at") or t["created_at"]) for t in turns]
    return {"patient_id": turns[0]["patient_id"], "interview_id": iid, "categories": cats, "exams": exams,
            "emergency": any(t.get("emergency_escalated") for t in turns), "time": max(stamps).isoformat(),
            "turns": [{"n": t["turn_index"], "question": t.get("question_en"), "reply": t.get("patient_reply"),
                       "choice": t.get("choice_id")} for t in turns]}

def _filter_rows_for_patient(rows, target_pid):
    if not target_pid or not rows:
        return rows, False
    has_pid_col = any((r.get("person_id") or r.get("patient_id")) for r in rows if isinstance(r, dict))
    if not has_pid_col:
        return rows, False
    filtered = [r for r in rows if same_person(r.get("person_id") or r.get("patient_id"), target_pid)]
    return filtered, True

def add_patient_data(case, window=120):
    notes = list(case.get("notes", []))
    if not (os.environ.get("VITALS_URL") and os.environ.get("VITALS_KEY")):
        return {**case, "notes": notes + ["Patient database not configured (VITALS_URL and VITALS_KEY missing)"]}
    raw_pid = str(case.get("patient_id") or "").strip()
    if raw_pid.upper() == "UNKNOWN":
        raw_pid = ""
    explicit_pid = bool(case.get("_explicit_patient_id")) or (raw_pid != "" and "_explicit_patient_id" not in case)
    target_pid = raw_pid if explicit_pid else ""
    try:
        talk = interview(target_pid or None)
    except RuntimeError as err:
        talk = None
        notes.append(f"interview: could not read ({explain(err)})")
    if not target_pid and talk and talk.get("patient_id"):
        target_pid = str(talk["patient_id"]).strip()
    if talk:
        anchor = parse_ts(talk["time"])
    elif case.get("anchor"):
        anchor = parse_ts(case["anchor"])
    else:
        anchor = datetime.now(timezone.utc)
    found = {}
    for name, (table, tcol) in TABLES.items():
        table = os.environ.get("VITALS_BP_TABLE", table) if name == "bp" else table
        try:
            rows, used = fetch_rows(table, tcol)
            rows, did_filter = _filter_rows_for_patient(rows, target_pid)
            chosen = pick(rows, used, anchor, window)
        except (RuntimeError, KeyError, ValueError) as err:
            notes.append(f"{name}: could not read table {table} ({explain(err)})")
            continue
        if chosen:
            found[name] = chosen
        elif did_filter:
            notes.append(f"{name}: no readings in {table} for patient {target_pid}")
        else:
            notes.append(f"{name}: table {table} is empty")
    out = {**case, "vitals": found, "interview": talk, "anchor_time": anchor.isoformat(), "notes": notes}
    if talk:
        if not target_pid and talk.get("patient_id"):
            out["patient_id"] = talk["patient_id"]
        out["consultation"] = {"symptoms": talk["categories"],
                               "factors": {"allergy": True} if "allergy" in talk["categories"] else {}}
        # Filter out unrelated earlier exams from the same person_id when the current interview specifies exams
        exam_to_models = {
            "eye": ("external_eye", "retina"),
            "oral": ("tongue",),
            "tongue": ("tongue",),
            "wound": ("wound_injury",),
            "pain_area": ("wound_injury",),
            "burn": ("burn_injury",),
            "allergy": ("skin",),
            "skin": ("skin",),
        }
        expected = {m for ex in (talk.get("exams") or []) for m in exam_to_models.get(ex, ())}
        if expected:
            out["results"] = {k: v for k, v in (out.get("results") or {}).items() if k in expected}
            if out.get("pending_images"):
                out["pending_images"] = {k: v for k, v in out["pending_images"].items() if k in expected}
    if target_pid:
        out["patient_id"] = target_pid
    elif not out.get("patient_id"):
        out["patient_id"] = "UNKNOWN"
    if not out.get("exam_date"):
        out["exam_date"] = anchor.date().isoformat()
    return out


def save_report_to_supabase(record, report_htmls):
    """Store generated condition level, guidance/doctor-verification payload, and report HTMLs in Supabase."""
    url = (os.environ.get("VITALS_URL") or "").strip().rstrip("/")
    key = (os.environ.get("VITALS_SERVICE_KEY") or os.environ.get("VITALS_KEY") or "").strip()
    table = (os.environ.get("REPORTS_TABLE") or "patient_reports").strip()
    if not url or not key:
        return {"status": "skipped", "reason": "VITALS_URL or VITALS_KEY missing"}

    iv = record.get("interview") or {}
    payload = {
        **({"id": record["report_id"]} if record.get("report_id") else {}),
        "patient_id": str(record.get("patient_id") or "unknown"),
        "interview_id": iv.get("interview_id"),
        "exam_date": record.get("exam_date"),
        "condition_level": record.get("condition_level", "non_critical"),
        "critical_reasons": record.get("critical_reasons") or [],
        "non_critical_guidance": record.get("non_critical_guidance"),
        "critical_conclusion": record.get("critical_conclusion"),
        "insights": record.get("insights") or [],
        "checks": record.get("checks") or [],
        "findings": [
            {k: v for k, v in f.items() if k != "image"}
            for f in (record.get("findings") or [])
        ],
        "patient_summary_report_html": report_htmls.get("patient", ""),
        "ai_insight_report_html": report_htmls.get("doctor", ""),
        "ai_summary_worker_html": report_htmls.get("healthcare worker", ""),
    }
    headers = {
        "apikey": key,
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }
    if key.startswith("eyJ"):
        headers["Authorization"] = "Bearer " + key
    for attempt in range(2):
        try:
            req = urllib.request.Request(
                f"{url}/rest/v1/{urllib.parse.quote(table, safe='')}",
                data=json.dumps(payload, default=str).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as reply:
                rows = json.load(reply)
                return {"status": "saved", "table": table, "row": rows[0] if rows else {}}
        except urllib.error.HTTPError as err:
            msg = err.read().decode("utf-8", errors="ignore")
            err.close()
            return {"status": "failed", "table": table, "error": f"HTTP {err.code}: {msg[:200]}"}
        except (urllib.error.URLError, OSError) as err:
            if attempt == 0:
                continue
            return {"status": "failed", "table": table, "error": str(getattr(err, "reason", err))}
