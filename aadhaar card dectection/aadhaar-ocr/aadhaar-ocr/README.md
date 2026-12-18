# Aadhaar number extraction (local, offline OCR)

Double-click **setup_and_run.bat**. First run installs Python 3.11 (if missing, via winget), a virtual
environment and all dependencies, runs the self-tests, then opens http://localhost:8501.
Later runs just launch the app. Internet is needed only for the first install.

## How it works
Webcam photo (browser) -> quality check -> RapidOCR (ONNX, local) -> 12-digit number finder
-> review screen (you correct/confirm) -> schema-validated JSON with the **masked** number only.

## Privacy behaviour
- Server binds to 127.0.0.1 only; no images or text leave the machine; no telemetry.
- Images and the full number live in memory only; nothing is written to disk or logs.
- Cancel, confirm or "Start new" discards the photo and the full number.
- JSON contains `XXXX XXXX 1234` only. `value` is always null.
- This is OCR, not verification. Checksum/pattern checks are only hints to flag likely misreads.
- 16-digit Virtual IDs are ignored. Numbers starting with 0/1 are ignored.

## Files
app.py (UI) · core/quality.py · core/ocr.py · core/extract.py · core/output.py (schema, masking) · tests/

## Troubleshooting
- Camera blank: allow camera in the browser address bar; close other apps using the webcam.
- "Image is blurry/too dark": retake; hold the number close, steady, well lit. Sidebar can skip the gate.
- Poor accuracy on a 640x480 webcam: Streamlit's camera widget picks the browser default resolution.
  If this happens, the next step is switching to a WebRTC capture at 1080p.
- Reinstall deps: delete `.venv\.deps_ok` and run the .bat again. Full reset: delete `.venv`.
- Port busy: close other Streamlit windows, or change `port` in `.streamlit/config.toml`.
- Run tests manually: `.venv\Scripts\python -m pytest -q tests`
