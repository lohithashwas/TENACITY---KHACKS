# PHCC patient guidance: Wave 0 foundation

Local web app (English). Runs MediaPipe pose, hand and face landmarkers plus OpenCV quality checks
on your webcam and drives a generic workflow engine. The included "Camera check" exam is a demo,
not a medical examination.

## Run (Windows, Python 3.10-3.12)
Double-click `run.bat`, or in PowerShell:

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python scripts\download_models.py
    python -m phcc.server

Open http://127.0.0.1:8005 in Chrome or Edge, allow nothing extra (the camera is read by Python, not the browser).
Press "Developer view" to see fps, model time, quality values and a landmark overlay.

## Tests
    python -m pytest -q

## Layout
- `phcc/config.py`      all thresholds (tune these on real tests)
- `phcc/vision.py`      landmarkers + debug overlay
- `phcc/quality.py`     brightness / contrast / sharpness checks
- `phcc/workflow.py`    states, holds, re-prompts, staff-assist escalation (exam-agnostic)
- `phcc/exams/`         one file per examination; register in `exams/__init__.py`
- `phcc/storage.py`     local SQLite audit events (no video or images stored in Wave 0)
- `phcc/static/`        patient web UI

## Adding an exam
Write `verify_*(obs) -> Verdict` functions, return a list of `Step`s, add it to `EXAMS`.

## Saved results
Every session (finished or ended early) is saved to `data/results/<session_id>/` with `result.json`, `summary.txt`,
`images/`, `data/` and `attempts/`; `data/results/index.jsonl` lists all sessions. Format: `docs/RESULT_FORMAT.md`,
example: `docs/example_result.json`. Use **End and save** on the screen to stop early and keep what was captured.

## Examinations available
- ECG electrodes (Wave 4): sit so the camera sees from the shoulders down to the lower chest (tilt the screen down or sit back; the head may be out of the picture). A dashed ring on your picture shows where each coloured electrode goes. Colours and sites are PROPOSALS in `ecg_electrodes` in `phcc/config.py`; tune the colours with `python scripts\ecg_colour_tool.py`. No ECG device is connected yet, so the record says "not recorded" (set `use_simulated_ecg` only to see the saved format with clearly labelled fake data).
- Eye examination (Wave 3): position, 9-dot gaze calibration, both-eye photos at centre/left/right/up/down, left-eye and right-eye crops. Opens full-screen with a target dot; keep the browser window the size you want to calibrate for. Photos from an ordinary webcam show the eyes coarsely.
- Breathing (Wave 2): sit upright, paced breathing with an animated circle, camera breath count (estimate only). Pulse oximeter not connected yet; the finger step is off (`breathing_finger_step` in `phcc/config.py`).
- Mouth and tongue photos / Mouth photo / Tongue photo (Wave 1): saves every attempt to `data/captures/<session>/`
- Camera check (Wave 0 demo)

## Call-staff trigger
Pressing **Call staff** raises one event handled by `phcc/notify.py`: staff screen at
http://127.0.0.1:8005/staff, `data/assist_requests.jsonl`, console line, beep (Windows),
optional webhook (`assist_webhook_url` in `phcc/config.py`) and any function added with
`register_handler()`. Replace or extend those when a real call system exists.

## Supabase upload setup (optional, automatic at end of exam)
Accepted `input_label` categories: `tongue`, `skin`, `burn`, `wound`, `retina`, `external_eye`.
- `tongue` captures upload as `tongue`.
- `eye` captures upload **one** image (`left_eye` or `right_eye`, else any captured eye image) as `external_eye`.
- `mouth` and `ecg_placement` stay local only and are skipped.

1. Install packages (already in `requirements.txt`):
   `pip install supabase python-dotenv`
2. Copy `.env.example` to `.env` in `phcc_guidance/` and set your owner Supabase Auth credentials (`SUPABASE_USER_EMAIL` and `SUPABASE_USER_PASSWORD`):
   - `SUPABASE_URL=https://wgnnyuwcfyxkjdzxyauw.supabase.co`
   - `SUPABASE_PUBLISHABLE_KEY=sb_publishable_NW8qVDcSLbRZhn1fGi-RzQ_XdVYM6eJ`
   - `SUPABASE_USER_EMAIL=<owner email>`
   - `SUPABASE_USER_PASSWORD=<owner password>`
3. Run an examination (Tongue or Eye) and check:
   - `GET http://127.0.0.1:8005/api/supabase/status`
   - The completion screen badge (`Supabase uploaded: ...`) and `result.json` -> `supabase_uploads`
   - Supabase Storage (`medical-images/<user_uuid>/...`) and `public.prediction_jobs` (`input_label`, `status = "pending"`).
