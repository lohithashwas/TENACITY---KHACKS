import json
import numpy as np
import cv2

from phcc import results
from phcc.acquisition import Capturer, AcquireResult
from phcc.config import Config
from phcc.context import ExamContext
from phcc.observation import Observation
from phcc.storage import Store
from phcc.workflow import State, Step, Verdict, Workflow

from .test_eye import eyes_face, GOOD_Q
from .test_wave1 import mouth_face, textured


class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def advance(self, s): self.t += s


def low_contrast(alpha, w=1280, h=720):
    g = cv2.convertScaleAbs(cv2.cvtColor(textured(w, h), cv2.COLOR_BGR2GRAY), alpha=alpha, beta=100 * (1 - alpha))
    return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)


def eye_obs(img, **kw):
    return Observation(face=eyes_face(), frame_full=img, width=1280, height=720, face_width=0.3,
                       eye_open=0.3, head_yaw=0.5, quality=GOOD_Q, **kw)


# ---- easier capture rules ------------------------------------------------------------------------
def test_small_eye_crop_with_little_contrast_is_accepted_but_same_picture_fails_for_the_mouth(tmp_path):
    cfg = Config(capture_dir=tmp_path)
    cap = Capturer(cfg, "s")
    flat = low_contrast(0.3)
    assert cap.capture_eye(eye_obs(flat), "left_eye", "left").ok                  # was "too flat" before
    mouth = Observation(face=mouth_face(0.1, 0.3), frame_full=flat, mouth_open=0.17, face_width=0.3)
    assert not cap.capture(mouth, "mouth", "mouth").ok


def test_picture_is_kept_flagged_after_enough_rejected_tries(tmp_path):
    cap = Capturer(Config(capture_dir=tmp_path, max_capture_attempts=3), "s")
    dark = Observation(face=mouth_face(0.1, 0.3), frame_full=textured(mean=15), mouth_open=0.17)
    r = [cap.capture(dark, "mouth", "mouth") for _ in range(3)]
    assert [x.ok for x in r] == [False, False, True]
    assert r[2].data["quality_ok"] is False and r[2].data["attempt"] == 3


# ---- engine: forgiving hold, timeout fallback, skip, end early --------------------------------------
def make_wf(verdict_box, **step_kw):
    steps = [Step("a", "A", "do a", lambda o: verdict_box["v"], 1.0, output="x", **step_kw),
             Step("b", "B", "do b", lambda o: Verdict(State.CORRECT), 1.0, output="y")]
    clock, ev = Clock(), []
    wf = Workflow("t", "T", steps, Config(), clock, lambda k, p: ev.append(k))
    wf.start()
    return wf, clock, ev


def test_brief_lapse_does_not_restart_hold_but_long_lapse_does():
    box = {"v": Verdict(State.CORRECT)}
    wf, clock, ev = make_wf(box, forgive_s=0.8)
    o = Observation(quality=GOOD_Q)
    wf.update(o); clock.advance(0.5); wf.update(o)
    box["v"] = Verdict(State.INCORRECT, "blink"); clock.advance(0.3); wf.update(o)      # 0.3 s lapse: forgiven
    box["v"] = Verdict(State.CORRECT); clock.advance(0.3); snap = wf.update(o)
    assert snap["step_index"] == 1                                                          # hold finished, not restarted
    wf3, c3, _ = make_wf(box3 := {"v": Verdict(State.CORRECT)}, forgive_s=0.8)
    wf3.update(o); c3.advance(0.5); wf3.update(o)
    box3["v"] = Verdict(State.INCORRECT, "looked away"); c3.advance(0.5); wf3.update(o)
    c3.advance(1.0); wf3.update(o)                                                          # lapse lasted over 0.8 s: hold restarts
    box3["v"] = Verdict(State.CORRECT); c3.advance(0.2)
    assert wf3.update(o)["step_index"] == 0


def test_timeout_fallback_takes_the_picture_anyway():
    box = {"v": Verdict(State.INCORRECT, "never right")}
    fb = lambda obs: AcquireResult(True, "", {"label": "x", "attempt": 1, "url": "/u", "quality": {}})
    wf, clock, ev = make_wf(box, timeout_s=20.0, fallback=fb)
    o = Observation(quality=GOOD_Q)
    clock.advance(10); assert wf.update(o)["step_index"] == 0
    clock.advance(11); snap = wf.update(o)
    assert snap["step_index"] == 1 and wf.results[0]["note"] == "timeout_fallback"
    assert wf.step_log[0]["note"] == "timeout_fallback"


def test_skip_becomes_available_then_moves_on_and_is_recorded():
    wf, clock, ev = make_wf({"v": Verdict(State.INCORRECT, "x")})
    o = Observation(quality=GOOD_Q)
    assert wf.update(o)["skip_available"] is False
    clock.advance(13)
    assert wf.update(o)["skip_available"] is True
    wf.skip_step()
    snap = wf.snapshot()
    assert snap["step_index"] == 1 and snap["steps"][0]["skipped"] and "step_skipped" in ev
    assert wf.step_log[0]["status"] == "skipped"


def test_end_early_keeps_results_and_status():
    wf, clock, ev = make_wf({"v": Verdict(State.CORRECT)})
    wf.end_early()
    snap = wf.snapshot()
    assert snap["status"] == "ended" and "exam_ended_early" in ev and snap["skip_available"] is False


# ---- the saved result package -------------------------------------------------------------------------
def build_session(tmp_path, finish_all):
    cfg = Config(capture_dir=tmp_path / "results", assist_log=tmp_path / "a.jsonl")
    store = Store(tmp_path / "db.sqlite3")
    session = store.new_session()
    store.log("consent_given", {"exam": "eye"})
    ctx = ExamContext(cfg, session, Capturer(cfg, session))
    img = textured(1280, 720)

    def acquire(label, which):
        return lambda obs: ctx.capturer.capture_eye(obs, label, which, {"target": [0.5, 0.5], "gaze_verified": False})

    steps = [Step("centre", "Look at the dot", "look", lambda o: Verdict(State.CORRECT), 0.5, output="both_centre",
                  acquire=acquire("both_centre", "both")),
             Step("left_eye", "Left eye", "look", lambda o: Verdict(State.CORRECT), 0.5, output="left_eye",
                  acquire=acquire("left_eye", "left"))]
    clock = Clock()
    wf = Workflow("eye", "Eye examination", steps, cfg, clock, store.log)
    wf.start()
    o = eye_obs(img)
    wf.update(o); clock.advance(0.6); wf.update(o)                       # step 1 done
    if finish_all:
        wf.update(o); clock.advance(0.6); wf.update(o)
    else:
        wf.end_early()
    assist = [{"id": 1, "ts": 1.0, "session": session, "step": "left_eye", "status": "open"}]
    return cfg, store, ctx, wf, assist


def test_package_for_ended_early_session(tmp_path):
    cfg, store, ctx, wf, assist = build_session(tmp_path, finish_all=False)
    res = results.finalize(wf, ctx, store, assist, cfg, patient_id="P-001")
    sdir = cfg.capture_dir / ctx.session
    for f in ("result.json", "summary.txt", "images/both_centre.jpg", "images/both_centre_full.jpg",
              "attempts/both_centre_try1.json"):
        assert (sdir / f).exists(), f
    on_disk = json.loads((sdir / "result.json").read_text())
    assert on_disk == json.loads(json.dumps(res, default=str))
    assert on_disk["status"] == "partial" and on_disk["patient_id"] == "P-001" and on_disk["consent"]["given"]
    assert [s["status"] for s in on_disk["steps"]] == ["completed", "not_done"]
    assert [i["label"] for i in on_disk["images"]] == ["both_centre"]
    assert {"ended_early", "gaze_not_confirmed:both_centre", "staff_called"} <= set(on_disk["flags"])
    assert on_disk["images"][0]["details"]["target"] == [0.5, 0.5]
    assert "Phase 1" in on_disk["notes"][0]
    assert "PARTIAL" in (sdir / "summary.txt").read_text()


def test_complete_session_and_reader(tmp_path):
    cfg, store, ctx, wf, assist = build_session(tmp_path, finish_all=True)
    results.finalize(wf, ctx, store, [], cfg)
    rows = results.list_results(cfg.capture_dir)
    assert len(rows) == 1 and rows[0]["status"] == "completed" and rows[0]["exam"] == "eye"
    loaded = results.load_result(cfg.capture_dir / rows[0]["result"].split("/")[0])
    assert [i["label"] for i in loaded["images"]] == ["both_centre", "left_eye"]
    assert all(__import__("os").path.exists(i["path"]) for i in loaded["images"])
    assert loaded["flags"] == ["gaze_not_confirmed:both_centre", "gaze_not_confirmed:left_eye"] and loaded["staff_assist"] == []


def test_breathing_and_calibration_become_measurement_files(tmp_path):
    cfg = Config(capture_dir=tmp_path / "results")
    store = Store(tmp_path / "db.sqlite3"); session = store.new_session()
    ctx = ExamContext(cfg, session, Capturer(cfg, session))
    wf = Workflow("breathing", "Breathing", [Step("breathe", "B", "go", lambda o: Verdict(State.CORRECT), 0.0, output="breathing")],
                  cfg, Clock(), store.log)
    wf.start()
    wf.results.append({"label": "breathing", "attempt": 1, "verified": True, "guided_cycles": 10, "observed_cycles": 10,
                       "observed_rate_per_min_estimate": 6.1, "pace_in_s": 4, "pace_out_s": 6, "paused_s": 0.0,
                       "series": {"t": [0.2], "v": [0.1]}, "breaths": []})
    wf.results.append({"label": "eye_calibration", "attempt": 1, "hidden": True, "verified": False, "mean_error": 0.4,
                       "points_used": 6, "points_total": 9})
    wf._complete_step(); res = results.finalize(wf, ctx, store, [], cfg)
    sdir = cfg.capture_dir / session
    assert json.loads((sdir / "data" / "breathing.json").read_text())["series"]["v"] == [0.1]
    assert (sdir / "data" / "eye_calibration.json").exists()
    kinds = {m["type"]: m for m in res["measurements"]}
    assert kinds["breathing"]["camera_counted_cycles"] == 10 and kinds["eye_gaze_calibration"]["verified"] is False
    assert "gaze_not_verified" in res["flags"] and res["images"] == []
