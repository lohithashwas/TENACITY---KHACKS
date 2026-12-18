"""Local web server. Binds to 127.0.0.1 only, nothing leaves the machine."""
import asyncio
import json
import pathlib
import time
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ecg, interview, supabase_upload
from .config import CONFIG
from .exams import EXAMS
from .pipeline import Pipeline
from .results import list_results, load_result
from .voice import VoiceBridge

STATIC = pathlib.Path(__file__).parent / "static"
AADHAAR_LOGIN_PATH = CONFIG.capture_dir.parent / "aadhaar_login.json"
CONFIG.capture_dir.mkdir(parents=True, exist_ok=True)
CONFIG.interview_dir.mkdir(parents=True, exist_ok=True)
pipeline = Pipeline()
voice_bridge = VoiceBridge()
interviews: dict[str, interview.InterviewSession] = {}


def _logged_in_patient() -> dict:
    if not AADHAAR_LOGIN_PATH.is_file():
        return {"patient_id": "", "masked_aadhaar": ""}
    try:
        data = json.loads(AADHAAR_LOGIN_PATH.read_text(encoding="utf-8"))
        return {
            "patient_id": str(data.get("patient_id") or "").strip(),
            "masked_aadhaar": str(data.get("masked_aadhaar") or "").strip(),
        }
    except Exception:
        return {"patient_id": "", "masked_aadhaar": ""}


class InterviewStartReq(BaseModel):
    language: str = "auto"
    patient_id: str = ""


class InterviewAnswerReq(BaseModel):
    interview_id: str
    transcript_text: str = ""
    stt_result: dict | None = None
    source: str = "speech"
    choice_id: str | None = None


class SpeakReq(BaseModel):
    text: str
    language: str = "en"


@asynccontextmanager
async def lifespan(app):
    pipeline.start()
    voice_bridge.start()
    yield
    voice_bridge.stop()
    pipeline.stop()


app = FastAPI(lifespan=lifespan)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/video")
def video():
    def frames():
        while True:
            jpg = pipeline.jpeg()
            if jpg:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            time.sleep(1 / 30)
    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    try:
        while True:
            await sock.send_json(pipeline.snapshot())
            await asyncio.sleep(0.1)
    except (WebSocketDisconnect, RuntimeError):
        pass


@app.get("/staff")
def staff_page():
    return FileResponse(STATIC / "staff.html")


@app.get("/api/login")
def get_login():
    return _logged_in_patient()


@app.post("/api/start/{exam_id}")
def start(exam_id: str, consent: int = 0, patient_id: str = "", mode: str = "", reason: str = "", interview_id: str = ""):
    if exam_id not in EXAMS:
        raise HTTPException(404, "Unknown examination")
    if CONFIG.require_consent and not consent:
        raise HTTPException(400, "Consent is required before the camera is used.")
    pid = (patient_id or "").strip() or _logged_in_patient()["patient_id"]
    pipeline.start_exam(exam_id, bool(consent), pid, mode=mode or None,
                        reason=reason or None, interview_id=interview_id or None)
    return {"ok": True}


@app.post("/api/ecg/mode/{mode}")
def set_ecg_mode(mode: str):
    if mode not in ("chest", "limbs"):
        raise HTTPException(400, "Mode must be 'chest' or 'limbs'")
    return {"ok": True, "ecg_mode": pipeline.switch_ecg_mode(mode)}


@app.get("/api/ecg/triggers")
def ecg_triggers(limit: int = 50):
    return ecg.read_triggers(CONFIG, limit=limit)


# ---- Voice STT/TTS bridge + Sahaaya bilingual interview endpoints -----------------------------------
@app.get("/api/voice/status")
def voice_status():
    return voice_bridge.status()


@app.post("/api/voice/transcribe")
async def voice_transcribe(request: Request, language: str = ""):
    body = await request.body()
    if not body or len(body) > 25_000_000:
        raise HTTPException(400, "Audio payload is empty or too large")
    stt_result = await asyncio.to_thread(voice_bridge.transcribe, body, language)
    transcript_text = interview.extract_stt_text(stt_result)
    return {"stt": stt_result, "transcript_text": transcript_text}


@app.post("/api/voice/speak")
async def voice_speak(req: SpeakReq):
    return await asyncio.to_thread(voice_bridge.speak, req.text, req.language)


@app.get("/api/voice/tts_audio/{wav_name}")
async def voice_tts_audio(wav_name: str):
    data = await asyncio.to_thread(voice_bridge.fetch_tts_audio, wav_name)
    if data is None:
        raise HTTPException(404, "Audio file not found")
    return Response(content=data, media_type="audio/wav")


@app.post("/api/interview/start")
def interview_start(req: InterviewStartReq):
    pid = (req.patient_id or "").strip() or _logged_in_patient()["patient_id"]
    sess = interview.InterviewSession(CONFIG, language=req.language, patient_id=pid)
    sess.save()
    interviews[sess.interview_id] = sess
    return sess.snapshot()


@app.post("/api/interview/answer")
def interview_answer(req: InterviewAnswerReq):
    sess = interviews.get(req.interview_id)
    if sess is None:
        raise HTTPException(404, "Unknown interview session")
    # Variable holding the transcribed speech text from the STT model
    transcript_text = (req.transcript_text or "").strip()
    if not transcript_text and req.stt_result:
        transcript_text = interview.extract_stt_text(req.stt_result)

    def _on_emergency(doc):
        pipeline.notifier.trigger({
            "session": doc["interview_id"],
            "exam": "interview",
            "exam_title": "Sahaaya Voice Intake",
            "step": "emergency_screen",
            "step_title": "Emergency Warning Sign Detected",
            "state": "INCORRECT",
            "message": "; ".join(doc["safety"]["warning_signs_reported"]),
            "rejected_captures": 0,
            "reason": "emergency_warning_sign_in_voice_interview",
        })

    return sess.submit_answer(transcript_text, stt_result=req.stt_result, source=req.source,
                              choice_id=req.choice_id, on_emergency=_on_emergency)


@app.post("/api/interview/{interview_id}/skip")
def interview_skip(interview_id: str):
    sess = interviews.get(interview_id)
    if sess is None:
        raise HTTPException(404, "Unknown interview session")
    return sess.skip_question()


@app.post("/api/interview/{interview_id}/finish")
def interview_finish(interview_id: str):
    sess = interviews.get(interview_id)
    if sess is None:
        raise HTTPException(404, "Unknown interview session")
    return sess.finish()


@app.get("/api/interview/{interview_id}")
def interview_get(interview_id: str):
    doc = interview.load_interview(CONFIG, interview_id)
    if doc is None:
        raise HTTPException(404, "Interview not found")
    return doc


@app.post("/api/finish")
def finish():
    return {"ok": True, "saved": pipeline.finish_exam()}


@app.post("/api/skip")
def skip():
    pipeline.skip_step()
    return {"ok": True}


@app.get("/api/results")
def results_list():
    return list_results(CONFIG.capture_dir)


@app.get("/api/supabase/status")
def supabase_status():
    ok, msg = supabase_upload.is_configured(CONFIG)
    return {"configured": ok, "message": msg or "Ready", "bucket": CONFIG.supabase_bucket, "table": CONFIG.supabase_table}


@app.post("/api/supabase/upload/{session_id}")
def supabase_upload_session(session_id: str):
    sdir = CONFIG.capture_dir / session_id
    if not (sdir / "result.json").exists():
        raise HTTPException(404, "Session result not found")
    doc = load_result(sdir)
    return supabase_upload.upload_session_results(doc, sdir, CONFIG)


@app.post("/api/stop")
def stop():
    pipeline.end_exam()
    return {"ok": True}


@app.post("/api/assist")
def assist():
    if pipeline.workflow:
        pipeline.workflow.request_assist()
    return {"ok": True}


@app.get("/api/assist/open")
def assist_open():
    return pipeline.notifier.open_requests()


@app.post("/api/assist/{req_id}/ack")
def assist_ack(req_id: int):
    if not pipeline.acknowledge_assist(req_id):
        raise HTTPException(404, "No open request with that id")
    return {"ok": True}


@app.post("/api/overlay/{on}")
def overlay(on: int):
    pipeline.overlay = bool(on)
    return {"overlay": pipeline.overlay}


app.mount("/results", StaticFiles(directory=str(CONFIG.capture_dir)), name="results")


@app.get("/api/events")
def events():
    return pipeline.store.recent()


if __name__ == "__main__":
    print(f"Open http://{CONFIG.server_host}:{CONFIG.server_port} in Chrome or Edge")
    uvicorn.run(app, host=CONFIG.server_host, port=CONFIG.server_port, log_level="warning")
