"""Writes the result package for one examination session, and reads it back.

Folder layout (one folder per session, under data/results/):

    <session_id>/
        result.json        the single file a processing module should read first
        summary.txt        the same, for a person
        images/            accepted pictures with plain names: mouth.jpg, tongue.jpg, both_centre.jpg, ...
                           (<name>.jpg is the cropped region, <name>_full.jpg the full camera frame)
        data/              measurements: breathing.json (full signal), eye_calibration.json, ...
        attempts/          every try, including rejected ones, each with its own .json
    index.jsonl            one line per finished session (in data/results/), appended when a session is saved

See docs/RESULT_FORMAT.md for the field-by-field description.
"""
import dataclasses
import json
import pathlib
import shutil
import sys
import time
from datetime import datetime

from . import __version__, interview
from .config import CONFIG, Config

SCHEMA_VERSION = "1.0"


def _iso(ts):
    return None if ts is None else datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def _jsonable(obj):
    if dataclasses.is_dataclass(obj):
        obj = dataclasses.asdict(obj)
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, pathlib.Path):
        return str(obj)
    return obj


def _write(path: pathlib.Path, payload) -> None:
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def finalize(wf, ctx, store, assist_requests, cfg: Config = CONFIG, patient_id=None) -> dict:
    """Build the result package for a finished or ended examination. Returns the result dict."""
    sdir = cfg.capture_dir / ctx.session
    (sdir / "images").mkdir(parents=True, exist_ok=True)
    (sdir / "data").mkdir(exist_ok=True)

    images, measurements, flags = [], [], []
    for r in wf.results:
        if r.get("series") is not None or r.get("label") == "eye_calibration":
            name = "breathing" if r.get("series") is not None else "eye_calibration"
            _write(sdir / "data" / f"{name}.json", r)
            if name == "breathing":
                measurements.append({
                    "type": "breathing", "file": "data/breathing.json", "verified": r.get("verified"),
                    "guided_cycles": r.get("guided_cycles"), "camera_counted_cycles": r.get("observed_cycles"),
                    "camera_rate_per_min_estimate": r.get("observed_rate_per_min_estimate"),
                    "pace_in_s": r.get("pace_in_s"), "pace_out_s": r.get("pace_out_s"), "paused_s": r.get("paused_s"),
                    "attempt": r.get("attempt"), "pulse_oximeter": "not connected",
                    "note": "Camera count is an estimate of visible movement, not a validated respiratory rate."})
                if not r.get("verified"):
                    flags.append("breathing_not_verified")
            else:
                measurements.append({
                    "type": "eye_gaze_calibration", "file": "data/eye_calibration.json", "verified": r.get("verified"),
                    "mean_error_fraction_of_screen": r.get("mean_error"), "points_used": r.get("points_used"),
                    "points_total": r.get("points_total"), "attempt": r.get("attempt")})
                if not r.get("verified"):
                    flags.append("gaze_not_verified")
            continue
        if r.get("label") == "ecg":
            _write(sdir / "data" / "ecg.json", r)
            wave = r.get("waveform") or {}
            measurements.append({
                "type": "ecg", "file": "data/ecg.json", "mode": r.get("mode", "chest"),
                "recorded": r.get("recorded"), "device": r.get("device"),
                "simulated": r.get("simulated"), "duration_s": r.get("duration_s"),
                "sample_rate_hz": r.get("sample_rate_hz"), "units": r.get("units"), "leads": sorted(wave.get("leads", {})),
                "placement_confirmed_by_camera": True,
                "trigger": r.get("trigger"),
                "note": "The camera confirms where the electrodes are. Electrical contact and signal quality are known only to the device."})
            if not r.get("recorded"):
                flags.append("ecg_not_recorded")
            if r.get("simulated"):
                flags.append("ecg_simulated_test_data")
            continue
        if not r.get("crop_file"):
            continue
        label = r["label"]
        src_crop, src_full = sdir / r["crop_file"], sdir / r["full_file"]
        shutil.copyfile(src_crop, sdir / "images" / f"{label}.jpg")
        shutil.copyfile(src_full, sdir / "images" / f"{label}_full.jpg")
        details = {}
        try:
            details = json.loads((sdir / r["meta_file"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        images.append({
            "label": label, "step": r.get("step"), "file": f"images/{label}.jpg", "full_frame_file": f"images/{label}_full.jpg",
            "attempt": r.get("attempt"), "quality": r.get("quality"), "quality_ok": r.get("quality_ok"),
            "note": r.get("note"), "details": details})
        if r.get("quality_ok") is False:
            flags.append(f"image_quality_below_limit:{label}")
        if details.get("gaze_verified") is False:
            flags.append(f"gaze_not_confirmed:{label}")
        if r.get("note") == "timeout_fallback":
            flags.append(f"taken_after_timeout:{label}")

    logged = {e["id"]: e for e in wf.step_log}
    steps = []
    for st in wf.steps:
        e = logged.get(st.id)
        steps.append(e if e else {"id": st.id, "title": st.title, "output": st.output, "status": "not_done"})
        if e and e["status"] == "skipped":
            flags.append(f"step_skipped:{st.id}")
    all_done = all(s["status"] == "completed" for s in steps)
    if wf.status != "completed" or not all_done:
        flags.append("ended_early" if wf.status == "ended" else "incomplete")
    status = "completed" if (wf.status == "completed" and all_done) else "partial"

    events = store.session_events(ctx.session)
    consent = next((e for e in events if e["kind"] == "consent_given"), None)
    assists = [{"id": a["id"], "requested_at": _iso(a["ts"]), "step": a.get("step"), "status": a.get("status")}
               for a in assist_requests if a.get("session") == ctx.session]
    if assists:
        flags.append("staff_called")

    started, ended = wf.started_wall, wf.ended_wall or time.time()
    interview_id = getattr(ctx, "interview_id", None)
    interview_doc = interview.load_interview(cfg, interview_id) if interview_id else None
    interview_summary = None
    if interview_doc is not None:
        _write(sdir / "data" / "interview.json", interview_doc)
        interview_summary = {
            "interview_id": interview_doc.get("interview_id"),
            "file": "data/interview.json",
            "language": interview_doc.get("language"),
            "matched_categories": interview_doc.get("matched_categories", []),
            "matched_keywords": interview_doc.get("matched_keywords", {}),
            "emergency_escalated": interview_doc.get("safety", {}).get("emergency_escalated", False),
            "handover_summary": interview_doc.get("handover", {}).get("summary"),
        }
        if interview_summary["emergency_escalated"]:
            flags.append("interview_emergency_escalated")

    result = {
        "schema_version": SCHEMA_VERSION,
        "session_id": ctx.session,
        "patient_id": patient_id,
        "triage_reason": getattr(ctx, "triage_reason", None),
        "interview": interview_summary,
        "exam": {"id": wf.exam_id, "title": wf.title},
        "status": status,
        "ended_reason": wf.end_reason,
        "started_at": _iso(started), "ended_at": _iso(ended),
        "duration_s": round(ended - started, 1) if started else None,
        "consent": {"given": consent is not None, "at": _iso(consent["ts"]) if consent else None},
        "software": {"name": "phcc-guidance", "version": __version__},
        "steps": steps,
        "images": images,
        "measurements": measurements,
        "flags": sorted(set(flags)),
        "staff_assist": assists,
        "notes": ["Phase 1 acquisition only: nothing in this record is a diagnosis.",
                  "Image files are unmirrored, as the camera saw them (the patient's left is on the right of the picture)."],
        "configuration": _jsonable(cfg),
    }
    _write(sdir / "result.json", result)
    (sdir / "summary.txt").write_text(_summary(result), encoding="utf-8")
    with open(cfg.capture_dir / "index.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"session_id": ctx.session, "exam": wf.exam_id, "status": status, "patient_id": patient_id,
                            "ended_at": result["ended_at"], "result": f"{ctx.session}/result.json"}) + "\n")
    return result


def _summary(r: dict) -> str:
    lines = [f"{r['exam']['title']}  ({r['status'].upper()})",
             f"Session {r['session_id']}   Patient ID: {r['patient_id'] or 'not entered'}",
             f"Started {r['started_at']}   Ended {r['ended_at']}   ({r['duration_s']} s)",
             f"Consent given: {'yes' if r['consent']['given'] else 'NO RECORD'}", "", "Steps:"]
    for s in r["steps"]:
        lines.append(f"  [{s['status']}] {s['title']}" + (f"  (output: {s['output']})" if s.get("output") else ""))
    if r["images"]:
        lines += ["", "Images (images/ folder):"]
        for i in r["images"]:
            q = i["quality"] or {}
            lines.append(f"  {i['file']}  attempt {i['attempt']}  sharpness {q.get('sharpness')}  brightness {q.get('brightness')}"
                         + ("" if i["quality_ok"] is not False else "  LOWER QUALITY KEPT"))
    for m in r["measurements"]:
        lines += ["", f"Measurement: {m['type']} ({m['file']})"]
        lines += [f"  {k}: {v}" for k, v in m.items() if k not in ("type", "file")]
    lines += ["", "Flags: " + (", ".join(r["flags"]) if r["flags"] else "none")]
    lines += ["", r["notes"][0]]
    return "\n".join(lines) + "\n"


def load_result(path) -> dict:
    """Read a saved session (folder or result.json) and add absolute file paths for convenience."""
    p = pathlib.Path(path)
    p = p / "result.json" if p.is_dir() else p
    result = json.loads(p.read_text(encoding="utf-8"))
    base = p.parent
    result["base_dir"] = str(base)
    for img in result.get("images", []):
        img["path"], img["full_frame_path"] = str(base / img["file"]), str(base / img["full_frame_file"])
    for m in result.get("measurements", []):
        m["path"] = str(base / m["file"])
    return result


def list_results(root=None) -> list:
    """All saved sessions, oldest first, as listed in index.jsonl."""
    root = pathlib.Path(root or CONFIG.capture_dir)
    idx = root / "index.jsonl"
    if not idx.exists():
        return []
    return [json.loads(line) for line in idx.read_text(encoding="utf-8").splitlines() if line.strip()]


if __name__ == "__main__":
    for row in list_results(sys.argv[1] if len(sys.argv) > 1 else None):
        print(f"{row['ended_at']}  {row['status']:9}  {row['exam']:13}  {row['result']}")
