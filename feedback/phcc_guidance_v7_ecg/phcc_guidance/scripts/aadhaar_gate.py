"""Launch Aadhaar OCR login before starting Sahaaya Patient Guidance, and wait for JSON output."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parents[2]
AADHAAR_DIR = REPO_ROOT / "aadhaar card dectection" / "aadhaar-ocr" / "aadhaar-ocr"
LOGIN_JSON = ROOT / "data" / "aadhaar_login.json"


def _valid_login(path: Path) -> dict | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("patient_id"):
            return data
    except Exception:
        return None
    return None


def main() -> int:
    if not (AADHAAR_DIR / "app.py").is_file():
        print(f"Aadhaar OCR app not found at {AADHAAR_DIR}; skipping Aadhaar gate.")
        return 0

    LOGIN_JSON.parent.mkdir(parents=True, exist_ok=True)
    if LOGIN_JSON.exists():
        LOGIN_JSON.unlink()

    venv_py = AADHAAR_DIR / ".venv" / "Scripts" / "python.exe"
    py = str(venv_py if venv_py.is_file() else sys.executable)

    env = os.environ.copy()
    env["PHCC_AADHAAR_JSON"] = str(LOGIN_JSON)

    print("Starting Aadhaar card login (http://127.0.0.1:8501)...")
    proc = subprocess.Popen(
        [py, "-m", "streamlit", "run", "app.py", "--server.port", "8501", "--server.headless", "true"],
        cwd=str(AADHAAR_DIR),
        env=env,
    )

    time.sleep(2.0)
    webbrowser.open("http://127.0.0.1:8501")

    try:
        while proc.poll() is None:
            data = _valid_login(LOGIN_JSON)
            if data:
                print(f"Aadhaar login captured: {data.get('masked_aadhaar') or data['patient_id']}")
                time.sleep(1.2)
                break
            time.sleep(0.4)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
