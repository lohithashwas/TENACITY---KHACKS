import json
from unittest.mock import patch

from phcc import interview, results, voice
from phcc.acquisition import Capturer
from phcc.config import CONFIG, Config
from phcc.context import ExamContext
from phcc.exams import EXAMS
from phcc.exams import skin as skin_exam
from phcc.observation import Observation
from phcc.storage import Store
from phcc.workflow import State, Step, Verdict, Workflow

from .test_wave1 import textured

GOOD_Q = {"brightness": 120.0, "contrast": 50.0, "sharpness": 100.0}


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
    assert interview.extract_stt_text(payload) == "எனக்கு காய்ச்சல் உள்ளது"
    assert interview.extract_stt_text({}) == ""


def test_bilingual_keyword_routing_including_wound_burn_allergy():
    mods_en, _ = interview.detect_symptoms("I have fever and headache since yesterday")
    assert mods_en == ["fever", "headache"]

    mods_ta, _ = interview.detect_symptoms("எனக்கு நேற்றிலிருந்து காய்சல் மற்றும் இருமல் இருக்கிறது")
    assert "fever" in mods_ta and "cough_cold" in mods_ta

    assert interview.detect_symptoms("I have a cut wound on my hand")[0] == ["wound"]
    assert interview.detect_symptoms("I got a hot water burn on my arm")[0] == ["burn"]
    assert interview.detect_symptoms("I have an itchy skin allergy rash")[0] == ["allergy"]
    assert interview.detect_symptoms("I have hand pain and leg pain")[0] == ["limb_pain"]


def test_limb_pain_asks_side_and_routes_to_exam(tmp_path):
    cfg = Config(capture_dir=tmp_path / "results", interview_dir=tmp_path / "interviews")
    sess = interview.InterviewSession(cfg, language="en")
    snap = sess.submit_answer("I have severe hand pain", source="speech")
    assert snap["current_question"]["id"] == "limb_side"
    assert [c["id"] for c in snap["current_question"]["choices"]] == ["ls_left", "ls_right", "ls_both", "none"]

    snap = sess.submit_answer("Left side", source="choice", choice_id="ls_left")
    assert snap["current_question"]["id"] == "limb_cause"

    snap = sess.submit_answer("Fall, twist or sprain", source="choice", choice_id="lc_fall")
    assert snap["current_question"]["id"] == "limb_visible"

    snap = sess.submit_answer("Burn or blister", source="choice", choice_id="lv_burn")
    assert snap["status"] == "ready"
    assert snap["recommended_exams"] == ["burn"]


def test_knee_pain_routes_to_pain_area(tmp_path):
    cfg = Config(capture_dir=tmp_path / "results", interview_dir=tmp_path / "interviews")
    sess = interview.InterviewSession(cfg, language="en")
    snap = sess.submit_answer("I have knee pain", source="speech")
    assert snap["current_question"]["id"] == "limb_side"
    snap = sess.submit_answer("Right side", source="choice", choice_id="ls_right")
    assert snap["current_question"]["id"] == "limb_cause"
    snap = sess.submit_answer("Fall, twist or sprain", source="choice", choice_id="lc_fall")
    assert snap["current_question"]["id"] == "limb_visible"
    snap = sess.submit_answer("None / Pain only", source="choice", choice_id="none")
    assert snap["status"] == "ready"
    assert snap["triage_reason"] == "limb_pain_care"
    assert snap["recommended_exams"] == ["pain_area"]


def test_burn_asks_when_and_how_and_routes_to_burn(tmp_path):
    cfg = Config(capture_dir=tmp_path / "results", interview_dir=tmp_path / "interviews")
    sess = interview.InterviewSession(cfg, language="en")
    snap = sess.submit_answer("Burn", source="choice", choice_id="c_burn")
    assert snap["current_question"]["id"] == "burn_when"
    snap = sess.submit_answer("Just now / Today", source="choice", choice_id="bw1")
    assert snap["current_question"]["id"] == "burn_how"
    snap = sess.submit_answer("Hot water, steam or oil", source="choice", choice_id="bh1")
    assert snap["status"] == "ready"
    assert snap["triage_reason"] == "burn_care"
    assert snap["recommended_exams"] == ["burn"]


def test_symptom_modules_have_2_to_3_relevant_questions_with_none_option():
    for mod in interview.SYMPTOM_MODULES:
        qs = mod["questions"]
        assert 2 <= len(qs) <= 3, mod["id"]
        for q in qs:
            assert any(ch.get("is_none") for ch in q["choices"]), (mod["id"], q["id"])


def test_standard_questions_and_none_answer_flow(tmp_path):
    cfg = Config(capture_dir=tmp_path / "results", interview_dir=tmp_path / "interviews")
    sess = interview.InterviewSession(cfg, language="auto", patient_id="P-101")
    assert sess.current_question["id"] == "main_complaint"

    # 1. Patient reports fever in Tamil -> queues 3 standard fever questions
    stt = {"detected_language": "ta", "language_confidence": 0.95,
           "transcription": {"original_text": "எனக்கு காய்ச்சல் இருக்கிறது"}}
    snap = sess.submit_answer(interview.extract_stt_text(stt), stt_result=stt, source="speech")
    assert snap["language"] == "ta"
    assert snap["status"] == "questioning"
    assert snap["current_question"]["id"] == "fever_duration"
    assert snap["remaining_questions"] == 2

    # 2. Patient answers duration -> moves to fever_associated (which has a None option)
    snap = sess.submit_answer("இரண்டு நாட்கள்", source="speech")
    assert snap["current_question"]["id"] == "fever_associated"
    assert any(c["is_none"] for c in snap["current_question"]["choices"])

    # 3. Patient answers "None" -> does NOT add irrelevant symptoms, moves cleanly to fever_med
    snap = sess.submit_answer("இல்லை", source="speech", choice_id="none")
    assert snap["current_question"]["id"] == "fever_med"
    assert [c["id"] for c in snap["matched_categories"]] == ["fever"]

    # 4. Final answer -> ready with oral + breathing
    snap = sess.submit_answer("None", source="speech", choice_id="none")
    assert snap["status"] == "ready"
    assert snap["recommended_exams"] == ["oral", "breathing"]

    saved_doc = json.loads((cfg.interview_dir / f"{sess.interview_id}.json").read_text(encoding="utf-8"))
    assert len(saved_doc["qa"]) == 4
    assert saved_doc["matched_categories"] == ["fever"]


def test_wound_burn_allergy_exams_identify_body_part_and_capture(tmp_path):
    import numpy as np
    cfg = Config(capture_dir=tmp_path / "results")
    store = Store(tmp_path / "db.sqlite3"); sid = store.new_session()
    ctx = ExamContext(cfg, sid, Capturer(cfg, sid))

    hand = np.zeros((21, 3))
    hand[:, 0] = 0.42   # right side of patient (< 0.5 in unmirrored image)
    hand[:, 1] = 0.50
    o = Observation(hands=[hand], width=640, height=360, frame_full=textured(1280, 720), quality=GOOD_Q)

    for exam_id, expected_label in (("wound", "wound"), ("burn", "burn"), ("allergy", "skin")):
        steps = EXAMS[exam_id]["build"](ctx)
        assert len(steps) == 2 and steps[1].output == expected_label
        v = steps[0].verify(o)
        assert v.state == State.CORRECT and "right hand" in v.message

        # Step 2 runs 3-2-1 countdown and captures on completion
        now = [0.0]
        wf = Workflow(exam_id, exam_id, [steps[1]], cfg, lambda: now[0], store.log)
        wf.start()
        s3 = wf.update(o)
        assert "3" in s3["message"] and s3["speak"] == "Taking image in 3"
        now[0] = 1.2
        s2 = wf.update(o)
        assert "2" in s2["message"] and s2["speak"] == "2"
        now[0] = 2.2
        s1 = wf.update(o)
        assert "1" in s1["message"] and s1["speak"] == "1"
        now[0] = 3.1
        wf.update(o)
        assert wf.status == "completed"
        assert wf.results[0]["label"] == expected_label
        meta = json.loads((cfg.capture_dir / sid / wf.results[0]["meta_file"]).read_text())
        assert meta["body_part"] == "right hand"
        assert meta["input_label"] == expected_label


def test_emergency_warning_triggers_escalation_and_stops(tmp_path):
    cfg = Config(capture_dir=tmp_path / "results", interview_dir=tmp_path / "interviews")
    sess = interview.InterviewSession(cfg, language="en")
    escalated = []
    snap = sess.submit_answer("I have severe chest pain and cannot breathe", on_emergency=escalated.append)
    assert snap["emergency_escalated"] is True
    assert snap["status"] == "emergency"
    assert len(escalated) == 1


def test_voice_bridge_browser_tts_default_and_mocked_transcribe(tmp_path):
    cfg = Config(voice_engine_dir=tmp_path / "missing", voice_auto_start=False, voice_tts_enabled=False)
    vb = voice.VoiceBridge(cfg)
    assert vb.status()["tts"]["mode"] == "browser"

    fake_stt = {"status": "success", "transcription": {"original_text": "fever"}}
    with patch("phcc.voice.urllib.request.urlopen") as m:
        m.return_value.__enter__.return_value.read.return_value = json.dumps(fake_stt).encode("utf-8")
        out = vb.transcribe(b"1234", language="en")
    assert out["transcription"]["original_text"] == "fever"
