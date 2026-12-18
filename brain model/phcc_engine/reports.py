"""Green and white report pages, one per audience, all built from the same case record."""
import base64, json, mimetypes, os
from html import escape as e
from pathlib import Path
from insight import NAMES, SRC

CSS = """:root{--g:#1b7f4b;--g2:#0f5c35;--gl:#e9f6ef;--line:#cfe6d8;--ink:#17301f}*{box-sizing:border-box}
body{margin:0;font:16px/1.55 system-ui,'Segoe UI',Arial,sans-serif;color:var(--ink);background:#fff}
header{background:var(--g);color:#fff;padding:22px 5vw}header h1{margin:0;font-size:1.5rem}header p{margin:.3rem 0 0;opacity:.92}
main{max-width:980px;margin:auto;padding:8px 5vw 48px}section{border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:16px 0}
h2{color:var(--g2);font-size:1.15rem;margin:0 0 10px}h3{color:var(--g2);margin:14px 0 6px}
.kp{list-style:none;padding:0;margin:0}.kp li{border-left:5px solid var(--g);background:var(--gl);padding:8px 12px;margin:8px 0;border-radius:6px}
.kp li.attention{border-color:#c98a00;background:#fff7e0}.kp li.alert{border-color:#b3261e;background:#fdeceb}
table{border-collapse:collapse;width:100%;display:block;overflow-x:auto}th,td{border-bottom:1px solid var(--line);padding:6px 10px;text-align:left;vertical-align:top}th{background:var(--gl)}
.chip{padding:1px 9px;border-radius:99px;font-size:.8rem;background:var(--gl);border:1px solid var(--line);white-space:nowrap}
.chip.attention,.chip.check{background:#fff7e0;border-color:#e3c36a}.chip.alert{background:#fdeceb;border-color:#e6a19c}.chip.muted{background:#f4f4f4;border-color:#ddd}
img{max-width:320px;width:100%;border-radius:10px;border:1px solid var(--line)}small,.muted{color:#4d6b57}a{color:var(--g)}
@media print{header{background:#fff;color:#000;border-bottom:3px solid var(--g)}}"""
PCHIP = {"normal": "Usual range", "attention": "Clinician will review", "alert": "Clinician will review", "check device": "Will be measured again"}
REPORT_TITLES = {
    "patient": "Patient Interaction Summary Report",
    "doctor": "Doctor's Diagnosis Report",
    "healthcare worker": "AI Insights Report",
}
REPORT_FILES = {
    "patient": "patient_interaction_summary_report.html",
    "doctor": "doctors_diagnosis_report.html",
    "healthcare worker": "ai_insights_report.html",
}

def ul(items):
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>" if items else "<p>None recorded.</p>"

def card(title, body):
    return f"<section><h2>{title}</h2>{body}</section>" if body else ""

def link(src):
    return f' <small>(<a href="{e(src["url"])}">{e(src["authority"])}</a>)</small>' if src else ""

def image(f):
    if not f["image"]:
        return "<p><i>Image unavailable.</i></p>"
    data = base64.b64encode(Path(f["image"]).read_bytes()).decode()
    return f'<img src="data:{mimetypes.guess_type(f["image"])[0]};base64,{data}" alt="examination image">'

def why(info, audience):
    if not info:
        return ""
    rows = []
    for name, f in info["factors"].items():
        if audience != "doctor" and f["state"] != "present":
            continue
        extra = f" — {e('; '.join(f['evidence']))}" if audience == "doctor" and f["evidence"] else ""
        rows.append(f"{e(name)}: <b>{f['state']}</b>{extra}" + (" <b>(conflicts with consultation)</b>" if f["conflict"] else ""))
    return (f"<p><b>Published fact:</b> {e(info['fact'])}<br>Source: <a href='{e(info['url'])}'>{e(info['authority'])}</a> (checked {info['checked']})</p>"
            "<p><b>Possible contributing factors</b> (not confirmed as the cause):</p>" + ul(rows))

def vitals_table(r, plain):
    if not r["checks"]:
        return ""
    head = "<tr><th>Measurement</th><th>Value</th><th>Result</th>" + ("" if plain else "<th>Taken</th><th>Note</th>") + "</tr>"
    rows = []
    for c in r["checks"]:
        label = PCHIP.get(c["status"], "Not used") if plain else c["status"]
        cls = {"not current": "muted", "not interpreted": "muted", "check device": "check"}.get(c["status"], c["status"])
        row = f"<td>{e(c['name'])}</td><td>{e(c['value'])}</td><td><span class='chip {cls}'>{e(label)}</span></td>"
        if not plain:
            when = (c["time"] or "unknown")[:16].replace("T", " ")
            row += f"<td>{e(when)}</td><td>{e(c['note'])}{link(SRC.get(c['src']))}</td>"
        rows.append(f"<tr>{row}</tr>")
    return "<table>" + head + "".join(rows) + "</table>"

def condition_banner(r, audience):
    level = r.get("condition_level", "non_critical")
    if level == "critical":
        crit = r.get("critical_conclusion") or {}
        reasons = ul([e(x) for x in crit.get("critical_reasons", [])])
        obs = ul([e(x) for x in crit.get("observed_summary", [])])
        supa_url = (os.environ.get("VITALS_URL") or "").strip().rstrip("/")
        supa_key = (os.environ.get("VITALS_KEY") or "").strip()
        supa_table = (os.environ.get("REPORTS_TABLE") or "patient_reports").strip()
        report_id = str(r.get("report_id") or "")
        cfg_json = json.dumps({"url": supa_url, "key": supa_key, "table": supa_table, "id": report_id})
        if audience == "doctor":
            return (
                "<section style='border:2px solid #b3261e;background:#fdeceb'>"
                "<h2 style='color:#b3261e'>CRITICAL CONDITION — Doctor Verification Required</h2>"
                f"<p><b>Why flagged critical:</b></p>{reasons}"
                f"<p><b>All observed data:</b></p>{obs}"
                f"<p><b>AI Conclusion:</b> {e(crit.get('conclusion', ''))}</p>"
                f"<p><b>{e(crit.get('verification_question', 'Is this conclusion correct?'))}</b></p>"
                "<div style='margin:10px 0'>"
                "<label style='margin-right:16px'><input type='radio' name='doc_ok' value='yes'> Yes, conclusion is correct</label>"
                "<label><input type='radio' name='doc_ok' value='no'> No, needs correction</label>"
                "</div>"
                "<p><label><b>Doctor Note:</b><br>"
                "<textarea id='docNote' rows='3' style='width:100%;padding:8px;border:1px solid #b3261e;border-radius:8px;font:inherit' "
                "placeholder='Enter clinical verification note or correction...'></textarea></label></p>"
                "<button type='button' id='saveDocBtn' onclick='saveDoctorReview()' "
                "style='background:#b3261e;color:#fff;border:0;padding:8px 16px;border-radius:8px;font-weight:600;cursor:pointer'>Save Doctor Review</button> "
                "<span id='docSaved' style='margin-left:8px;font-weight:600;color:#17301f'></span>"
                "<script>"
                f"const _SUPA_CFG={cfg_json};"
                "async function saveDoctorReview(){"
                "const sel=document.querySelector('input[name=doc_ok]:checked');"
                "const val=sel?sel.value:'';"
                "const note=(document.getElementById('docNote').value||'').trim();"
                "const st=document.getElementById('docSaved');"
                "if(!val && !note){st.style.color='#b3261e';st.textContent='Please select Yes/No or enter a note.';return;}"
                "const rec={ok:val,note:note,ts:Date.now()};"
                "localStorage.setItem('phcc_doc_review', JSON.stringify(rec));"
                "if(_SUPA_CFG.id) localStorage.setItem('phcc_doc_review_'+_SUPA_CFG.id, JSON.stringify(rec));"
                "if(!_SUPA_CFG.url || !_SUPA_CFG.key || !_SUPA_CFG.id){st.style.color='#1b7f4b';st.textContent='Saved locally (Supabase not linked).';return;}"
                "st.style.color='#4d6b57';st.textContent='Saving to database...';"
                "const body={doctor_confirmed:val==='yes'?true:(val==='no'?false:null),doctor_note:note};"
                "const hdrs={'apikey':_SUPA_CFG.key,'Content-Type':'application/json','Prefer':'return=representation'};"
                "if(_SUPA_CFG.key.startsWith('eyJ')) hdrs['Authorization']='Bearer '+_SUPA_CFG.key;"
                "try{"
                "const res=await fetch(_SUPA_CFG.url+'/rest/v1/'+encodeURIComponent(_SUPA_CFG.table)+'?id=eq.'+encodeURIComponent(_SUPA_CFG.id),{method:'PATCH',headers:hdrs,body:JSON.stringify(body)});"
                "if(!res.ok){const t=await res.text();st.style.color='#b3261e';st.textContent='Database error ('+res.status+'): '+t.slice(0,120);return;}"
                "st.style.color='#1b7f4b';st.textContent='Saved to Supabase database!';"
                "}catch(err){st.style.color='#b3261e';st.textContent='Network error: '+err.message;}"
                "}"
                "</script>"
                "</section>"
            )
        if audience == "patient":
            return (
                "<section style='border:2px solid #b3261e;background:#fdeceb'>"
                "<h2 style='color:#b3261e'>CRITICAL — Immediate Doctor Review Needed</h2>"
                f"<p>Urgent signs were observed. A full report has been sent for doctor confirmation.</p>{reasons}"
                "<div id='docSummaryBox' style='margin-top:12px;padding:12px 14px;border-radius:10px;border:1.5px solid #cfe6d8;background:#ffffff'>"
                "<p style='margin:0 0 4px;font-weight:700;color:#0f5c35'>Doctor Review Summary</p>"
                "<p id='docSummaryStatus' style='margin:0;color:#4d6b57'>Waiting for doctor confirmation and note...</p>"
                "<p id='docSummaryNote' style='margin:6px 0 0;display:none'></p>"
                "</div>"
                "<script>"
                f"const _PAT_CFG={cfg_json};"
                "function _renderDocSummary(confirmed, note){"
                "const box=document.getElementById('docSummaryBox');"
                "const st=document.getElementById('docSummaryStatus');"
                "const nt=document.getElementById('docSummaryNote');"
                "if(confirmed===null && !note){return;}"
                "box.style.borderColor='#1b7f4b';box.style.background='#e9f6ef';"
                "if(confirmed===true){st.style.color='#0f5c35';st.innerHTML='<b>Confirmed by Doctor:</b> The doctor confirmed the AI assessment.';}"
                "else if(confirmed===false){st.style.color='#b3261e';st.innerHTML='<b>Reviewed by Doctor:</b> The doctor noted a correction to the AI assessment.';}"
                "else{st.style.color='#0f5c35';st.innerHTML='<b>Doctor Review Added:</b>';}"
                "if(note){nt.style.display='block';nt.innerHTML='<b>Doctor\\'s Note:</b> '+note.replace(/&/g,'&amp;').replace(/</g,'&lt;');}"
                "else{nt.style.display='none';}"
                "}"
                "function _checkLocalReview(){"
                "const raw=_PAT_CFG.id ? localStorage.getItem('phcc_doc_review_'+_PAT_CFG.id) : localStorage.getItem('phcc_doc_review');"
                "if(!raw) return;"
                "try{const d=JSON.parse(raw);const c=d.ok==='yes'?true:(d.ok==='no'?false:null);_renderDocSummary(c,d.note||'');}catch(e){}"
                "}"
                "async function _pollSupaReview(){"
                "if(!_PAT_CFG.url || !_PAT_CFG.key || !_PAT_CFG.id) return;"
                "const hdrs={'apikey':_PAT_CFG.key};"
                "if(_PAT_CFG.key.startsWith('eyJ')) hdrs['Authorization']='Bearer '+_PAT_CFG.key;"
                "try{"
                "const r=await fetch(_PAT_CFG.url+'/rest/v1/'+encodeURIComponent(_PAT_CFG.table)+'?id=eq.'+encodeURIComponent(_PAT_CFG.id)+'&select=doctor_confirmed,doctor_note',{headers:hdrs});"
                "if(!r.ok) return;"
                "const rows=await r.json();"
                "if(rows && rows[0]){_renderDocSummary(rows[0].doctor_confirmed, rows[0].doctor_note||'');}"
                "}catch(e){}"
                "}"
                "window.addEventListener('storage', _checkLocalReview);"
                "_checkLocalReview(); _pollSupaReview(); setInterval(_pollSupaReview, 2000);"
                "</script>"
                "</section>"
            )
        return (
            "<section style='border:2px solid #b3261e;background:#fdeceb'>"
            "<h2 style='color:#b3261e'>CRITICAL — Immediate Doctor Review Needed</h2>"
            f"<p>Urgent signs were observed. A full report has been sent for doctor confirmation.</p>{reasons}</section>"
        )

    nc = r.get("non_critical_guidance")
    if not nc:
        return ""
    srcs = ", ".join(
        f"<a href='{e(s['url'])}' target='_blank' rel='noopener'>{e(s['authority'])}</a>"
        if s.get("url") else e(s.get("authority", ""))
        for s in nc.get("sources", [])
    )
    return (
        "<section style='border:2px solid #1b7f4b;background:#e9f6ef'>"
        "<h2 style='color:#0f5c35'>NON-CRITICAL — Easy Summary &amp; What to Follow</h2>"
        f"<p><b>Reason:</b> {e(nc.get('reason', ''))}</p>"
        f"<p><b>What we found:</b> {e(nc.get('finding', ''))}</p>"
        "<p><b>What you need to follow:</b></p>" + ul([e(x) for x in nc.get("follow", [])]) +
        f"<p><small><b>Trusted source:</b> {srcs} (reviewed medical reference — not a diagnosis)</small></p>"
        "</section>"
    )


def render(r, audience, summary=None):
    plain = audience == "patient"
    title = REPORT_TITLES.get(audience, f"{audience.title()} report")
    out = [f"<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
           f"<title>{e(title)}</title><style>{CSS}</style>",
           f"<header><h1>{e(title)}</h1><p>Patient {e(str(r['patient_id']))} · examined {e(r['exam_date'])} · "
           f"Condition: <b>{e(r.get('condition_level', 'non_critical').replace('_', ' ').upper())}</b> · "
           "DRAFT: needs clinician review. AI observations are not a diagnosis.</p></header><main>"]
    out.append(condition_banner(r, audience))
    out.append(card("What is happening", "<ul class='kp'>" + "".join(
        f"<li class='{i['level']}'>{e(i['plain'] if plain else i['text'])}{'' if plain else link(i['source'])}</li>"
        for i in r["insights"]) + "</ul>" if r["insights"] else ""))
    if summary and summary[0]:
        out.append(card("Summary written by local AI (check it against the details)", "<p>" + " ".join(e(s["text"]) for s in summary[0]) + "</p>"))
    elif summary and audience == "doctor":
        out.append(f"<p><i>AI summary left out: {e(summary[1])}.</i></p>")
    out.append(card("Vitals", vitals_table(r, plain)))
    iv = r.get("interview")
    if iv and not plain:
        turns = "".join(f"<tr><td>{t['n']}</td><td>{e(t['question'] or '')}</td><td>{e(t['reply'] or '')}</td><td>{e(t['choice'] or '')}</td></tr>" for t in iv["turns"])
        out.append(card("Interview", "<table><tr><th>#</th><th>Question</th><th>Patient reply</th><th>Choice</th></tr>" + turns
                        + "</table><p class='muted'>Replies are speech-to-text and may contain errors.</p>"))
    body = ""
    for f in r["findings"]:
        body += f"<h3>{NAMES[f['model']]}</h3>" + image(f)
        if plain:
            body += "<p>" + (f"The check noticed something that may relate to <b>{e(f['top'])}</b>. A clinician needs to confirm it."
                             if f["flagged"] and f["model"] != "tongue" else "A clinician will review this examination. This check cannot rule out a problem.") + "</p>"
        else:
            body += f"<p>Top model label: <b>{e(f['top'])}</b>, score {f['score']:g} ({'above' if f['flagged'] else 'not above'} display threshold; not a disease probability)</p>"
            src = f.get("source")
            if src:
                body += f"<p><small>Model {e(str(src.get('model')))} · job {e(str(src.get('job')))} · processed {e(str(src.get('processed_at')))}</small></p>"
        if audience == "doctor":
            body += "<details><summary>All scores</summary>" + ul([f"{e(k)}: {v:g}" for k, v in f["all_scores"]]) + "</details>"
        body += why(f["explanation"], audience)
    for p in (r.get("pending_images") or {}).values():
        body += f"<h3>{NAMES.get(p['model'], p['model'])}</h3>" + image(p)
        body += "<p><i>Image uploaded and queued for AI model analysis (status: pending). A clinician will review it.</i></p>"
    out.append(card("Examinations", body))
    if not plain:
        hist = r.get("history") or []
        if hist:
            latest = hist[0]
            hist_html = (
                "<p><b>Latest / Most Recent History (Priority):</b> "
                + e(f"{latest['recorded_on'] or 'undated'} · {latest['category']}: {latest['name']} {latest['value'] or ''} [{latest['status'] or 'status unknown'}]")
                + "</p>"
            )
            past = hist[1:]
            if past:
                gist = "; ".join(
                    f"{h['name']} ({h['recorded_on'] or 'undated'})" for h in past[:5]
                ) + (f"; +{len(past) - 5} more" if len(past) > 5 else "")
                hist_html += (
                    f"<p class='muted'><b>Past History Gist ({len(past)} earlier):</b> {e(gist)}</p>"
                    "<details><summary>View all past records</summary>"
                    + ul([e(f"{h['recorded_on'] or 'undated'} {h['category']}: {h['name']} {h['value'] or ''} [{h['status'] or 'status unknown'}]") for h in past])
                    + "</details>"
                )
        else:
            hist_html = "<p>None recorded.</p>"
        out.append(card("Patient History", hist_html))
        out.append(card("Missing information", ul([e(m) for m in r["missing"]])))
    out.append(card("Next step", "<p>Review these results with a qualified clinician.</p>") + "</main></html>")
    return "\n".join(out)
