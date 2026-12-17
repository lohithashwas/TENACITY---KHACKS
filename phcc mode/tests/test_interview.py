import json
from unittest.mock import patch

from phcc import interview, results, voice
from phcc.acquisition import Capturer
from phcc.config import CONFIG, Config
from phcc.context import ExamContext
from phcc.storage import Store
from phcc.workflow import State, Step, Verdict, Workflow


def test_breath_cycles_default_is_three():
    assert CONFIG.breath_cycles == 3
    assert CONFIG.voice_tts_enabled is False


def test_extract_stt_text_from_voice_engine_payload():
    payload = {
        "status": "success",
        "task": "speech_to_text",
        "detected_language": "ta",
        "language_confidence": 0.92,
        "transcription": {"original_text": "எனக்கு காய்ச்சல் உள்ளது"},
    }
    transcript_text = interview.extract_stt_text(payload)
    assert transcript_text == "எனக்கு காய்ச்சல் உள்ளது"
    assert interview.extract_stt_text({}) == ""


def test_bilingual_keyword_routing_english_and_tamil():
    mods_en, hits_en = interview.detect_symptoms("I have fever and headache since yesterday")
    assert mods_en == ["fever", "headache"]
    assert "fever" in hits_en["fever"] and "headache" in hits_en["headache"]

    mods_ta, hits_ta = interview.detect_symptoms("எனக்கு நேற்றிலிருந்து காய்சல் மற்றும் இருமல் இருக்கிறது")
    assert "fever" in mods_ta and "cough_cold" in mods_ta
    assert "காய்சல்" in hits_ta["fever"] and "இருமல்" in hits_ta["cough_cold"]

    mods_none, _ = interview.detect_symptoms("I feel generally tired since Monday")
    assert mods_none == []


def test_fast_two_step_narrowing_and_json_persistence(tmp_path):
    cfg = Config(capture_dir=tmp_path / "results", interview_dir=tmp_path / "interviews")
    sess = interview.InterviewSession(cfg, language="auto", patient_id="P-101")
    assert sess.current_question["id"] == "main_complaint"
    assert len(sess.current_question["choices"]) >= 6

    # 1. Patient speaks Tamil complaint about chest pain -> moves to 1 short narrowing question with choices
    stt = {"detected_language": "ta", "language_confidence": 0.95,
           "transcription": {"original_text": "எனக்கு நெஞ்சு வலி இருக்கிறது"}}
    transcript_text = interview.extract_stt_text(stt)
    snap = sess.submit_answer(transcript_text, stt_result=stt, source="speech")
    assert snap["language"] == "ta"
    assert snap["status"] == "narrowing"
    assert snap["matched_categories"][0]["id"] == "chest_heart"
    assert snap["current_question"]["id"] == "narrow_chest"
    assert len(snap["current_question"]["choices"]) == 3

    # 2. Patient says "option 1" / "one" -> narrows directly to ready + ["ecg", "breathing"]
    snap = sess.submit_answer("option 1", source="speech")
    assert snap["status"] == "ready"
    assert snap["emergency_escalated"] is False
    assert snap["recommended_exams"] == ["ecg", "breathing"]

    saved_path = cfg.interview_dir / f"{sess.interview_id}.json"
    assert saved_path.exists()
    saved_doc = json.loads(saved_path.read_text(encoding="utf-8"))
    assert saved_doc["last_transcript_text"] == "option 1"
    assert saved_doc["matched_categories"] == ["chest_heart"]

    store = Store(tmp_path / "db.sqlite3"); sid = store.new_session()
    ctx = ExamContext(cfg, sid, Capturer(cfg, sid), triage_reason=snap["triage_reason"], interview_id=sess.interview_id)
    wf = Workflow("ecg", "ECG electrodes", [Step("p", "P", "go", lambda o: Verdict(State.CORRECT), 0.0)], cfg, lambda: 0.0, store.log)
    wf.start(); wf._complete_step()
    res = results.finalize(wf, ctx, store, [], cfg, patient_id="P-101")
    assert res["interview"]["interview_id"] == sess.interview_id
    assert (cfg.capture_dir / sid / "data" / "interview.json").exists()


def test_no_keyword_fallback_asks_general_narrowing_choice(tmp_path):
    cfg = Config(capture_dir=tmp_path / "results", interview_dir=tmp_path / "interviews")
    sess = interview.InterviewSession(cfg, language="en")
    snap = sess.submit_answer("I am just not feeling well today", source="speech")
    assert snap["status"] == "narrowing"
    assert snap["fallback_general_questions"] is True
    assert snap["current_question"]["id"] == "general_narrow"

    # Patient speaks/taps choice 2 ("Headache or eyes") -> narrows to ["eye", "breathing"]
    snap = sess.submit_answer("two", source="speech")
    assert snap["status"] == "ready"
    assert snap["recommended_exams"] == ["eye", "breathing"]


def test_emergency_warning_triggers_escalation_and_stops(tmp_path):
    cfg = Config(capture_dir=tmp_path / "results", interview_dir=tmp_path / "interviews")
    sess = interview.InterviewSession(cfg, language="en")
    escalated = []
    snap = sess.submit_answer("I have severe chest pain and cannot breathe", on_emergency=escalated.append)
    assert snap["emergency_escalated"] is True
    assert snap["status"] == "emergency"
    assert len(escalated) == 1
    assert "urgent medical attention" in snap["current_question"]["text"]


def test_voice_bridge_browser_tts_default_and_mocked_transcribe(tmp_path):
    cfg = Config(voice_engine_dir=tmp_path / "missing", voice_auto_start=False, voice_tts_enabled=False)
    vb = voice.VoiceBridge(cfg)
    st = vb.status()
    assert st["tts"]["mode"] == "browser" and st["tts"]["ready"] is True

    fake_stt = {"status": "success", "transcription": {"original_text": "fever"}}
    with patch("phcc.voice.urllib.request.urlopen") as m:
        m.return_value.__enter__.return_value.read.return_value = json.dumps(fake_stt).encode("utf-8")
        out = vb.transcribe(b"1234", language="en")
    assert out["transcription"]["original_text"] == "fever"
