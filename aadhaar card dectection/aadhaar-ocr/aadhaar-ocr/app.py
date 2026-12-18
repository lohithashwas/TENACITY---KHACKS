import base64
import json
import os
from pathlib import Path
import re
import cv2
import numpy as np
import streamlit as st
import streamlit.components.v1 as components
from core import extract, ocr, output, quality

_CAM_DIR = Path(__file__).resolve().parent / "cam_component"
_aadhaar_cam = components.declare_component("aadhaar_cam", path=str(_CAM_DIR))

st.set_page_config(page_title="Sahaaya Aadhaar Login", page_icon="🪪", layout="centered")
st.markdown("""
<style>
  .stApp { background-color: #edf3f2; color: #102a33; }
  .block-container {
    background: #ffffff;
    border: 2px solid #c9d8d3;
    border-radius: 20px;
    padding: 2rem 2.2rem !important;
    margin-top: 2rem;
    box-shadow: 0 10px 28px rgba(16,42,51,0.08);
  }
  h1 { color: #102a33 !important; font-weight: 700 !important; }
  div[data-testid="stAlert"] {
    background-color: #e8f6ef !important;
    border: 1.5px solid #178252 !important;
    color: #102a33 !important;
    border-radius: 12px !important;
  }
  .stButton > button[kind="primary"], button[data-testid="baseButton-primary"] {
    background-color: #178252 !important;
    border-color: #178252 !important;
    color: #ffffff !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
  }
  .stButton > button[kind="primary"]:hover {
    background-color: #126942 !important;
    border-color: #126942 !important;
  }
  .stButton > button {
    border-radius: 12px !important;
    border: 2px solid #c9d8d3 !important;
    font-weight: 600 !important;
  }
</style>
""", unsafe_allow_html=True)
S = st.session_state
S.setdefault("cam_n", 0)
S.setdefault("stage", "capture")
S.setdefault("result", None)
S.setdefault("final", None)


def clear_sensitive():
    for k in ("result", "num_input", "reveal", "confirm_cb"):
        S.pop(k, None)
    S["cam_n"] += 1          # new camera widget => previous photo is dropped from memory


def reset():
    clear_sensitive()
    S["final"] = None
    S["stage"] = "capture"


def do_confirm():
    res = S["result"]
    digits = re.sub(r"\s", "", S.get("num_input", ""))
    match = next((c for c in res.candidates if c.digits == digits), None) if len(res.candidates) == 1 else None
    try:
        S["final"] = output.build_result(
            digits,
            status=res.status if match else "ok",
            confidence=match.conf if match else None,
            source="ocr" if match else "user_entry",
            warnings=[] if not match else res.warnings,
            user_confirmed=True,
        )
        login_path = Path(os.environ.get("PHCC_AADHAAR_JSON") or (Path(__file__).resolve().parent / "aadhaar_login.json"))
        login_path.parent.mkdir(parents=True, exist_ok=True)
        login_payload = {
            "patient_id": digits,
            "masked_aadhaar": S["final"]["fields"]["aadhaar_number"]["masked_value"],
            "aadhaar": S["final"],
        }
        login_path.write_text(json.dumps(login_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        S["stage"] = "done"
        clear_sensitive()
    except Exception:
        S["stage"] = "error"


st.title("Sahaaya Patient Login (Aadhaar)")
st.info("Show your Aadhaar card to the camera to log in. "
        "Your Aadhaar number is used as your Patient ID for this checkup.")

with st.sidebar:
    st.header("Options")
    skip_gate = st.checkbox("Skip image-quality gate (not recommended)", value=False)
    st.caption("Images stay in memory only and are discarded after processing or cancel.")

# ---------------------------------------------------------------- capture
if S["stage"] == "capture":
    st.markdown("**Tips:** flat surface · align card inside the green rectangle · hold steady · "
                "auto-captures when the card is detected (English & தமிழ் voice active).")
    shot_b64 = _aadhaar_cam(key=f"cam{S['cam_n']}", default=None)
    if shot_b64 and isinstance(shot_b64, str) and "," in shot_b64:
        raw = base64.b64decode(shot_b64.split(",", 1)[1])
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            st.error("Could not read the photo. Please retake it.")
            st.stop()
        rep = quality.assess(img)
        for m in rep.warnings:
            st.warning(m)
        if rep.blocking and not skip_gate:
            for m in rep.blocking:
                st.error(m)
            st.button("Retake photo", on_click=reset)
            st.stop()
        with st.spinner("Processing image…"):
            res = extract.extract_aadhaar(ocr.run_ocr(img))
            if not res.candidates:
                res = extract.extract_aadhaar(ocr.run_ocr(ocr.enhance(img)))
        del img
        S["result"] = res
        S["num_input"] = res.candidates[0].digits if len(res.candidates) == 1 else ""
        S["stage"] = "review"
        st.rerun()

# ---------------------------------------------------------------- review
elif S["stage"] == "review":
    res = S["result"]
    st.subheader("Review required")
    for w in res.warnings:
        st.warning(w)
    if res.status == "ambiguous":
        st.write("Candidates found: " + ", ".join(f"`{output.mask(c.digits)}`" for c in res.candidates))
    st.write(f"Extraction status: **{res.status}**")

    st.text_input("Aadhaar number (correct it if OCR misread it)", key="num_input",
                  type="password", max_chars=14)
    digits = re.sub(r"\s", "", S.get("num_input", ""))
    valid = extract.valid_format(digits)
    if S.get("num_input"):
        if valid:
            st.markdown(f"Masked: `{output.mask(digits)}`")
            if not extract.checksum_ok(digits):
                st.warning("These digits don't match the expected check pattern, so one may be wrong. "
                           "(A pattern match would not prove validity either.)")
        else:
            st.error("Enter exactly 12 digits, starting with 2-9.")
    if st.checkbox("Show digits to compare with the card", key="reveal") and digits:
        st.code(" ".join(digits[i:i + 4] for i in range(0, len(digits), 4)))
    ok = st.checkbox("I compared this with the card and it is correct", key="confirm_cb")

    c1, c2 = st.columns(2)
    c1.button("Confirm", type="primary", disabled=not (valid and ok), on_click=do_confirm)
    c2.button("Cancel / retake", on_click=reset)

# ---------------------------------------------------------------- done / error
elif S["stage"] == "done":
    st.success("Aadhaar verified! Starting Sahaaya Patient Guidance...")
    st.json(S["final"])
    st.download_button("Download JSON", json.dumps(S["final"], indent=2, ensure_ascii=False),
                       file_name="aadhaar_extraction.json", mime="application/json")
    st.button("Start new", on_click=reset)
else:
    st.error("Output failed schema validation and was not produced. Please retry.")
    st.button("Retry", on_click=reset)
