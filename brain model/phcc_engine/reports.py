"""Three audience views rendered from the same case record."""
import base64, mimetypes
from html import escape as e
from pathlib import Path

PLAIN = {"tongue": "Tongue", "skin": "Skin", "burn_injury": "Injury", "wound": "Wound",
         "retina": "Back of the eye", "external_eye": "Front of the eye"}

def ul(items):
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>" if items else "<p>None recorded.</p>"

def image(f):
    if not f["image"]:
        return "<p><i>Image unavailable.</i></p>"
    data = base64.b64encode(Path(f["image"]).read_bytes()).decode()
    return f'<img style="max-width:320px" src="data:{mimetypes.guess_type(f["image"])[0]};base64,{data}" alt="examination image">'

def why(info, audience):
    if not info:
        return ""
    rows = []
    for name, f in info["factors"].items():
        if audience != "doctor" and f["state"] != "present":
            continue
        extra = f" — {e('; '.join(f['evidence']))}" if audience == "doctor" and f["evidence"] else ""
        clash = " <b>(conflicts with consultation)</b>" if f["conflict"] else ""
        rows.append(f"{e(name)}: <b>{f['state']}</b>{extra}{clash}")
    return (f"<p><b>Published fact:</b> {e(info['fact'])}<br>Source: <a href='{e(info['url'])}'>"
            f"{e(info['authority'])}</a> (checked {info['checked']})</p>"
            "<p><b>Possible contributing factors</b> (not confirmed as the cause):</p>" + ul(rows))

def render(r, audience, summary=None):
    out = [f"<!doctype html><meta charset='utf-8'><title>{audience} report</title>",
           f"<h1>{audience.title()} report — DRAFT, needs clinician review</h1>",
           f"<p>Patient {e(r['patient_id'])} · examined {e(r['exam_date'])}</p>",
           "<p>AI observations are not a diagnosis.</p>"]
    if r["alerts"]:
        out.append("<h2>Warning signs</h2>" + ul([f"{e(a['text'])} (<a href='{e(a['url'])}'>CDC</a>)" for a in r["alerts"]]))
    if summary:
        sentences, problem = summary
        if sentences:
            out.append("<h2>Summary written by local AI (check against the details below)</h2><p>"
                       + " ".join(e(s["text"]) for s in sentences) + "</p>")
        elif audience == "doctor":
            out.append(f"<p><i>AI summary left out: {e(problem)}.</i></p>")
    out.append("<h2>Reported complaints</h2>" + ul([e(c) for c in r["complaints"]]))
    out.append("<h2>Examinations</h2>")
    for f in r["findings"]:
        out.append(f"<h3>{PLAIN[f['model']]}</h3>" + image(f))
        if audience == "patient":
            if f["flagged"] and f["model"] != "tongue":
                out.append(f"<p>The computer check noticed something that may relate to <b>{e(f['top'])}</b>. A clinician needs to confirm it.</p>")
            else:
                out.append("<p>Please discuss this examination with your clinician. This check cannot rule out a problem.</p>")
        else:
            flag = "above" if f["flagged"] else "not above"
            out.append(f"<p>Top model label: <b>{e(f['top'])}</b>, score {f['score']} ({flag} display threshold; not a disease probability)</p>")
        src = f.get("source")
        if src and audience != "patient":
            out.append("<p><small>Model " + e(str(src.get("model"))) + " · job " + e(str(src.get("job"))) + " · processed " + e(str(src.get("processed_at"))) + "</small></p>")
        if audience == "doctor":
            out.append("<details><summary>All scores</summary>" + ul([f"{e(k)}: {v}" for k, v in f["all_scores"]]) + "</details>")
        out.append(why(f["explanation"], audience))
    if audience != "patient":
        out.append("<h2>Previous records</h2>" + ul([e(f"{h['recorded_on'] or 'undated'} {h['category']}: {h['name']} {h['value'] or ''} [{h['status'] or 'status unknown'}]") for h in r["history"]]))
        out.append("<h2>Missing information</h2>" + ul([e(m) for m in r["missing"]]))
    out.append("<h2>Next step</h2><p>Review these results with a qualified clinician.</p>")
    return "\n".join(out)
