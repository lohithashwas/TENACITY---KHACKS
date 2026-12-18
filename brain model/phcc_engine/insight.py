"""Turns verified data into plain 'what is happening' statements. Fixed rules with named sources."""
SRC = {
 "bp": {"authority": "American Heart Association", "url": "https://www.heart.org/en/health-topics/high-blood-pressure/why-high-blood-pressure-is-a-silent-killer/what-are-the-symptoms-of-high-blood-pressure"},
 "crisis": {"authority": "AHA/ACC 2017 guideline (table in Am J Lifestyle Med)", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC6367881/table/table2-1559827618785554"},
 "temp": {"authority": "US Centers for Disease Control and Prevention", "url": "https://www.cdc.gov/port-health/php/definitions-symptoms-reportable-illness"},
 "hr": {"authority": "American Heart Association", "url": "https://www.heart.org/en/healthy-living/exercise-and-physical-activity/fitness-basics/target-heart-rates"},
 "spo2": {"authority": "MedlinePlus (US National Library of Medicine)", "url": "https://www.medlineplus.gov/lab-tests/pulse-oximetry/"}}
NAMES = {"tongue": "Tongue image", "skin": "Skin image", "burn_injury": "Injury image", "wound": "Wound image",
         "retina": "Retina image", "external_eye": "External eye image"}
CATS = {"eye": ("external_eye", "retina"), "oral": ("tongue",), "skin": ("skin",), "wound": ("wound",), "burn": ("burn_injury",)}
LEVELS = {"alert": 0, "attention": 1, "info": 2}

def num(row, key):
    try:
        return float(row[key])
    except (KeyError, TypeError, ValueError):
        return None

def stamp(t):
    return t[:16].replace("T", " ") + " UTC" if t else "unknown time"

def ago(minutes):
    return f"{minutes / 1440:.0f} days" if minutes > 2880 else f"{minutes / 60:.1f} h"

def bp_class(s, d):
    if s > 180 or d > 120: return "severe hypertension"
    if s >= 140 or d >= 90: return "stage 2 hypertension"
    if s >= 130 or d >= 80: return "stage 1 hypertension"
    return "elevated" if s >= 120 else "normal"

def item(name, value, status, note, plain, src=None, level=None):
    return dict(name=name, value=value, status=status, note=note, plain=plain, src=src, level=level)

def evaluate(key, row):
    out = []
    if key == "temperature" and num(row, "temperature_c") is not None:
        c, f = num(row, "temperature_c"), num(row, "temperature_f")
        v = f"{c:g} °C" + (f" ({f:g} °F)" if f is not None else "")
        if c < 34 or c > 42:
            out.append(item("Temperature", v, "check device", "Not plausible for a body temperature; probably a sensor or contact problem. Repeat the measurement.",
                            "The temperature reading looks wrong, so staff will measure again.", level="attention"))
        elif c >= 38:
            out.append(item("Temperature", v, "attention", "In the fever range (38.0 °C or higher). Measurement site is not recorded.",
                            "Your temperature reading was high. A clinician will check it again.", "temp", "attention"))
        else:
            out.append(item("Temperature", v, "normal", "Below the 38.0 °C fever threshold.", "Your temperature reading did not show a fever.", "temp"))
    if key == "band":
        s = num(row, "spo2")
        if s is not None:
            low = s < 95
            out.append(item("SpO2", f"{s:g} %", "attention" if low else "normal",
                            "Below the usual 95-100 % range (pulse oximeters can be off by 2-4 %)." if low else "Within the usual 95-100 % range.",
                            "Your oxygen level reading was a little lower than usual. A clinician will check it." if low else "Your oxygen level reading was in the usual range.",
                            "spo2", "attention" if low else None))
        for col, name in (("stress", "Stress score"), ("ecg", "ECG sample")):
            if row.get(col) is not None:
                out.append(item(name, f"{row[col]:g}", "not interpreted", "Scale or units are not defined in the database.", "Recorded for the clinician."))
    if key == "bp":
        s, d, hr = num(row, "sys"), num(row, "dia"), num(row, "hr")
        if s is not None and d is not None:
            cls = bp_class(s, d)
            plain = {"normal": "Your blood pressure reading was in the normal range.",
                     "elevated": "Your blood pressure reading was slightly above normal. One reading is not a diagnosis.",
                     "severe hypertension": "Your blood pressure reading is very high. Tell the staff immediately."}.get(
                     cls, "Your blood pressure reading was higher than normal. One reading is not a diagnosis; it will be checked again.")
            level = {"normal": None, "elevated": "info", "severe hypertension": "alert"}.get(cls, "attention")
            out.append(item("Blood pressure", f"{s:g}/{d:g} mm Hg", "normal" if cls == "normal" else "alert" if level == "alert" else "attention",
                            f"In the '{cls}' range. One reading does not diagnose hypertension.", plain, "crisis" if level == "alert" else "bp", level))
        if hr is not None:
            ok = 60 <= hr <= 100
            out.append(item("Heart rate", f"{hr:g} bpm", "normal" if ok else "attention",
                            "Within the usual resting range of 60-100 bpm." if ok else "Outside the usual resting range of 60-100 bpm; resting state is not recorded.",
                            "Your heart rate was in the usual range." if ok else "Your heart rate was outside the usual range. Activity or nerves can cause this; a clinician will check.",
                            "hr", None if ok else "attention"))
    if key == "glucose" and num(row, "mg_dl") is not None:
        out.append(item("Glucose", f"{num(row, 'mg_dl'):g} mg/dL ({num(row, 'mmol_l'):g} mmol/L)", "not interpreted",
                        "Needs fasting or meal context to interpret.", "Recorded for the clinician."))
    return out

def currency(items, m, when, gap):
    for it in items:
        if m is False:
            it.update(status="not current", level=None, plain="This reading is too old to use today.",
                      note=f"Latest reading is from {stamp(when)}, {ago(gap)} from the examination. Not used.")
        elif m is None and it["level"]:
            it.update(level="info", note=it["note"] + " Time of this reading is unknown.")
    return items

CRITICAL_BURN_LABELS = {"2nd degree burn", "3rd degree burn", "deep burn", "severe burn"}
CRITICAL_RETINA_LABELS = {"severe", "proliferative dr", "proliferative"}
CRITICAL_SKIN_LABELS = {"melanoma", "basal cell carcinoma", "squamous cell carcinoma", "actinic keratoses"}
CRITICAL_WOUND_LABELS = {"diabetic", "venous", "pressure", "infected"}


def classify_condition(record, checks, insights):
    """Split case into 'critical' vs 'non_critical' from vitals, interview, alerts, and model findings."""
    reasons = []
    iv = record.get("interview") or {}
    if iv.get("emergency"):
        reasons.append("Emergency warning sign reported during patient voice intake.")
    for a in record.get("alerts") or []:
        reasons.append(f"Clinical alert triggered: {a.get('text')}.")
    for c in checks:
        if c.get("status") == "not current":
            continue
        if c.get("status") == "alert":
            reasons.append(f"Critical vital: {c['name']} is {c['value']} ({c['note']}).")
        elif c["name"] == "Temperature":
            val = num({"v": str(c["value"]).split()[0]}, "v")
            if val is not None and val >= 39.5:
                reasons.append(f"High fever: Temperature {c['value']}.")
        elif c["name"] == "SpO2":
            val = num({"v": str(c["value"]).split()[0]}, "v")
            if val is not None and val < 90:
                reasons.append(f"Low oxygen saturation: SpO2 {c['value']}.")
        elif c["name"] == "Heart rate":
            val = num({"v": str(c["value"]).split()[0]}, "v")
            if val is not None and (val < 45 or val > 130):
                reasons.append(f"Abnormal heart rate: {c['value']}.")

    for f in record.get("findings") or []:
        if not f.get("flagged"):
            continue
        top = str(f.get("top") or "").lower()
        m = f.get("model")
        if m == "burn_injury" and any(k in top for k in CRITICAL_BURN_LABELS):
            reasons.append(f"Burn check flagged '{f['top']}' (requires urgent doctor review).")
        elif m == "retina" and any(k in top for k in CRITICAL_RETINA_LABELS):
            reasons.append(f"Retina check flagged '{f['top']}' (requires specialist review).")
        elif m == "skin" and any(k in top for k in CRITICAL_SKIN_LABELS):
            reasons.append(f"Skin check flagged '{f['top']}' (requires doctor evaluation).")
        elif m == "wound" and any(k in top for k in CRITICAL_WOUND_LABELS):
            reasons.append(f"Wound check flagged '{f['top']}' (requires doctor wound care).")

    cats = {c.lower() for c in (iv.get("categories") or [])}
    if "chest_heart" in cats and any(i["level"] in ("alert", "attention") for i in insights):
        reasons.append("Chest discomfort/heart symptoms with abnormal observation.")

    level = "critical" if reasons else "non_critical"
    return level, reasons


def build_non_critical_guidance(record, checks, insights):
    """Build a short, easy-to-read self-care summary with trusted medical sources for non-critical cases."""
    iv = record.get("interview") or {}
    cats = iv.get("categories") or []
    flagged = [f for f in (record.get("findings") or []) if f.get("flagged") and f.get("model") != "tongue"]
    attn_checks = [c for c in checks if c.get("status") == "attention"]

    reason_parts = []
    if cats:
        reason_parts.append(f"You reported: {', '.join(cats)}.")
    if attn_checks:
        reason_parts.append("Observations needing routine follow-up: " + "; ".join(f"{c['name']} ({c['value']})" for c in attn_checks) + ".")
    if flagged:
        reason_parts.append("Camera screening noted: " + ", ".join(f"{NAMES.get(f['model'], f['model'])} -> {f['top']}" for f in flagged) + ".")
    if not reason_parts:
        reason_parts.append("Your measurements and camera checks did not show any urgent warning signs.")

    steps = [
        "Rest, stay well hydrated, and monitor how you feel over the next 24 hours.",
        "Keep any affected skin, wound, or eye area clean and avoid rubbing or applying unprescribed creams.",
        "Visit the outpatient clinic or call staff if symptoms worsen, fever rises, or new pain/breathing trouble starts.",
    ]
    sources = []
    for i in insights:
        s = i.get("source")
        if s and s not in sources:
            sources.append(s)
    for f in flagged:
        exp = f.get("explanation")
        if exp and exp.get("authority"):
            s = {"authority": exp["authority"], "url": exp.get("url", "")}
            if s not in sources:
                sources.append(s)
    if not sources:
        sources.append(SRC["temp"])

    return {
        "reason": " ".join(reason_parts),
        "finding": (
            f"Non-critical condition noted ({', '.join(f['top'] for f in flagged)})."
            if flagged else "No critical abnormality detected in current screening."
        ),
        "follow": steps,
        "sources": sources[:4],
    }


def build_critical_conclusion(record, checks, critical_reasons):
    """Build observed-data conclusion for doctor confirmation on critical cases."""
    obs = []
    for c in checks:
        obs.append(f"{c['name']}: {c['value']} [{c['status']}]")
    for f in record.get("findings") or []:
        obs.append(f"{NAMES.get(f['model'], f['model'])}: {f['top']} (score {f['score']:g})")
    iv = record.get("interview") or {}
    if iv.get("categories"):
        obs.append(f"Reported symptoms: {', '.join(iv['categories'])}")
    return {
        "critical_reasons": critical_reasons,
        "observed_summary": obs,
        "conclusion": "Critical indicators detected (" + "; ".join(critical_reasons) + "). Immediate clinician review is required.",
        "verification_question": "Doctor Verification: Is this AI conclusion correct based on the observed data?",
        "doctor_confirmed": None,
        "doctor_note": "",
    }


def build(record):
    checks, ins = [], []
    def add(level, text, plain, source=None):
        ins.append(dict(level=level, text=text, plain=plain, source=source))
    for key, v in (record.get("vitals") or {}).items():
        for it in currency(evaluate(key, v["row"]), v["matched"], v["time"], v["gap_min"]):
            it.update(time=v["time"], matched=v["matched"])
            checks.append(it)
            if it["level"]:
                add(it["level"], f"{it['name']} {it['value']}: {it['note']}", it["plain"], SRC.get(it["src"]))
    for a in record["alerts"]:
        add("alert", a["text"], a["text"], {"authority": "US Centers for Disease Control and Prevention", "url": a["url"]})
    iv, found = record.get("interview"), {f["model"]: f for f in record["findings"]}
    said = []
    if iv:
        if iv["emergency"]:
            add("alert", "The interview flagged an emergency escalation.", "The interview flagged this visit as urgent. Tell the staff now.")
        said = iv["categories"]
        add("info", f"Interview: topics detected - {', '.join(said) or 'none'}; exams suggested - {', '.join(iv['exams']) or 'none'}.",
            f"You told us about: {', '.join(said) or 'nothing specific'}.")
        for ex in iv["exams"]:
            models = CATS.get(ex)
            if models and not any(m in found for m in models):
                add("attention", f"The interview suggested a '{ex}' examination, but no result is available yet (not done or still processing).",
                    "One more check is still to be done.")
            elif ex == "ecg":
                add("info", "The interview suggested ECG; an ECG sample is in the band data (not interpreted)." if "band" in (record.get("vitals") or {})
                    else "The interview suggested ECG; no ECG data found.", "A heart trace check was suggested.")
            elif not models:
                add("info", f"The interview suggested '{ex}'; this system has no data source for it.", "Another check was suggested for the clinician.")
    for m, f in found.items():
        name = NAMES[m]
        covered = [c for c in said if m in CATS.get(c, ())]
        if m == "tongue":
            labels = ", ".join(k for k, _ in f["all_scores"][:6])
            add("info", f"{name}: labels detected - {labels} (traditional tongue-observation categories; not interpreted medically).",
                "A tongue picture was taken for the clinician to review.")
        elif f["flagged"]:
            present = [n for n, x in (f["explanation"] or {"factors": {}})["factors"].items() if x["state"] == "present"]
            add("attention", f"{name}: model's top label is '{f['top']}' (score {f['score']:g}, not a probability)."
                + (f" Possible contributing factors on record: {', '.join(present)}." if present else ""),
                f"The {name.lower()} check noticed something that may relate to '{f['top']}'. A clinician needs to confirm it.")
        elif covered:
            add("attention", f"{name}: top label is '{f['top']}' ({f['score']:g}) but the interview reports {covered[0]}. A normal image result does not rule out a problem; clinical examination is needed.",
                f"The {name.lower()} check did not clearly show a problem, but you reported one. A clinician will examine you.")
        else:
            add("info", f"{name}: top label '{f['top']}' ({f['score']:g}); nothing above the display threshold.",
                f"The {name.lower()} check did not find a clear problem. It cannot rule one out.")
    sorted_ins = sorted(ins, key=lambda i: LEVELS[i["level"]])
    level, crit_reasons = classify_condition(record, checks, sorted_ins)
    non_crit = build_non_critical_guidance(record, checks, sorted_ins) if level == "non_critical" else None
    crit_box = build_critical_conclusion(record, checks, crit_reasons) if level == "critical" else None
    return {
        "checks": checks,
        "insights": sorted_ins,
        "condition_level": level,
        "critical_reasons": crit_reasons,
        "non_critical_guidance": non_crit,
        "critical_conclusion": crit_box,
    }
