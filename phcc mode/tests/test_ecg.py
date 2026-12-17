import json
import math
import numpy as np
import cv2

from phcc import devices, ecg, results
from phcc.acquisition import Capturer
from phcc.config import CONFIG, Config
from phcc.context import ExamContext
from phcc.exams import EXAMS
from phcc.exams import ecg as ecg_exam
from phcc.observation import Observation
from phcc.storage import Store
from phcc.workflow import State, Step, Verdict, Workflow

from .test_wave1 import textured

W, H = 640, 360
SPECS = CONFIG.ecg_electrodes
RA, LA, LL = SPECS
GOOD_Q = {"brightness": 120.0, "contrast": 50.0, "sharpness": 100.0}


def pose(sw=0.25, my=0.2, vis=0.9):
    p = np.zeros((33, 4))
    p[11] = [0.5 + sw / 2, my, 0, vis]          # patient's left shoulder is on the right of the unmirrored picture
    p[12] = [0.5 - sw / 2, my, 0, vis]
    p[0] = [0.5, my - 0.15, 0, vis]
    return p


def obs(electrodes=None, hands=None, **kw):
    return Observation(pose=pose(**kw), width=W, height=H, electrodes=electrodes or {}, hands=hands or [],
                       quality=GOOD_Q, timestamp=1.0)


def at(spec, dx=0.0, dy=0.0, base=None):
    c = ecg.site_circle(base or obs(), spec)
    return {"x": c[0] + dx, "y": c[1] + dy, "area": 400.0}


# ---- colour detection ------------------------------------------------------------------------------
def disc_frame():
    f = np.full((H, W, 3), (150, 150, 150), np.uint8)
    cv2.circle(f, (100, 200), 14, (30, 30, 220), -1)      # red
    cv2.circle(f, (300, 200), 14, (30, 220, 230), -1)     # yellow
    cv2.circle(f, (500, 200), 14, (50, 200, 50), -1)      # green
    cv2.circle(f, (320, 60), 3, (30, 30, 220), -1)        # tiny red speck: below the minimum size
    return f


def test_detects_each_colour_at_the_right_place():
    d = ecg.detect_electrodes(disc_frame(), SPECS)
    assert set(d) == {"RA", "LA", "LL"}
    assert abs(d["RA"]["x"] - 100) < 2 and abs(d["LA"]["x"] - 300) < 2 and abs(d["LL"]["y"] - 200) < 2
    assert d["RA"]["area"] > 400


def test_detects_teal_green_medical_electrode_and_ignores_blue():
    # Medical green ECG tabs sit around OpenCV H=90..95 (teal-green); blue objects (H>=100) must not trigger LL.
    f = np.full((H, W, 3), (150, 150, 150), np.uint8)
    teal_bgr = cv2.cvtColor(np.uint8([[[92, 165, 185]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
    blue_bgr = cv2.cvtColor(np.uint8([[[105, 190, 185]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
    cv2.circle(f, (260, 180), 14, teal_bgr, -1)
    cv2.circle(f, (480, 220), 28, blue_bgr, -1)
    d = ecg.detect_electrodes(f, CONFIG.ecg_limb_electrodes)
    assert "LL" in d and abs(d["LL"]["x"] - 260) < 2 and abs(d["LL"]["y"] - 180) < 2


def test_grey_picture_and_ignore_circle():
    assert ecg.detect_electrodes(np.full((H, W, 3), 140, np.uint8), SPECS) == {}
    d = ecg.detect_electrodes(disc_frame(), SPECS, ignore_circle=(100, 200, 40))
    assert "RA" not in d and "LA" in d


# ---- geometry ----------------------------------------------------------------------------------------
def test_sites_sit_on_the_right_sides_and_hands_are_recognised():
    o = obs()
    ra, la, ll = (ecg.site_circle(o, s) for s in SPECS)
    assert ra[0] < la[0]                                   # patient's right shoulder is on the image's left
    assert ll[1] > la[1] + 0.8 * 0.25 * W                  # lower chest is well below the shoulder
    hand = np.zeros((21, 3)); hand[:, 0] = 100 / W; hand[:, 1] = 100 / H; hand[4] = [130 / W, 130 / H, 0]
    assert ecg.held_by_hand(obs(hands=[hand]), 115, 115) and not ecg.held_by_hand(obs(hands=[hand]), 400, 300)


def test_move_hints_use_body_words():
    o = obs()
    spec = RA
    cx, cy, r = ecg.site_circle(o, spec)
    mid_x = W / 2
    assert "middle of your chest" in ecg.move_hint(o, spec, cx - 40, cy, (cx, cy, r))    # RA is on the image's left: further left = too far out
    assert "side of your body" in ecg.move_hint(o, spec, cx + 40, cy, (cx, cy, r))
    assert "lower" in ecg.move_hint(o, spec, cx, cy - 40, (cx, cy, r))
    assert "higher" in ecg.move_hint(o, spec, cx, cy + 40, (cx, cy, r))
    cx2, cy2, r2 = ecg.site_circle(o, LA)
    assert "middle of your chest" in ecg.move_hint(o, LA, cx2 + 40, cy2, (cx2, cy2, r2))   # LA on the other side: mirror image


# ---- placement verification ---------------------------------------------------------------------------
def test_pose_problems():
    v = ecg_exam.make_verify_place(SPECS, 0)
    assert v(obs(sw=0.1)).message.startswith("Please sit a little closer")
    assert "sit back" in v(obs(my=0.8)).message
    assert v(obs(vis=0.1)).state == State.UNCERTAIN


def test_place_first_electrode():
    v = ecg_exam.make_verify_place(SPECS, 0)
    base = obs()
    assert "pick up the red electrode" in v(obs()).message and v(obs()).state == State.NOT_STARTED
    assert v(obs({"RA": at(RA, base=base)})).state == State.CORRECT
    out = v(obs({"RA": at(RA, dy=80, base=base)}))
    assert out.state == State.INCORRECT and "higher" in out.message
    assert "red electrode" in out.message
    assert "That is the yellow electrode" in v(obs({"LA": at(RA, base=base)})).message           # wrong one, in the red site
    assert "I can see the yellow electrode. Please use the red one" in v(obs({"LA": at(LA, base=base)})).message


def test_already_placed_electrodes_do_not_confuse_later_steps():
    v = ecg_exam.make_verify_place(SPECS, 1)                                  # now placing yellow
    base = obs()
    placed_red = {"RA": at(RA, base=base)}
    assert "pick up the yellow electrode" in v(obs(placed_red)).message       # red in its own site is ignored
    assert v(obs({**placed_red, "LA": at(LA, base=base)})).state == State.CORRECT
    stray_red = {"RA": at(RA, dx=-200, base=base)}                              # red NOT in its site any more
    assert "I can see the red electrode" in v(obs(stray_red)).message


def test_marks_are_drawn_for_the_patient():
    v = ecg_exam.make_verify_place(SPECS, 2)
    o = obs({"LL": at(LL, dy=60)})
    v(o)
    kinds = sorted(m["kind"] for m in o.marks)
    assert kinds == ["blob", "site"] and any("green here" in m["text"] for m in o.marks)


def test_final_check_and_recording_rules():
    ctx = ExamContext(CONFIG, "s")
    ctx.ecg_device = devices.NullEcg()
    check = ecg_exam.make_verify_all(ctx, SPECS, False)
    base = obs()
    allin = {s["name"]: at(s, base=base) for s in SPECS}
    assert check(obs(allin)).state == State.CORRECT
    missing = dict(allin); del missing["LA"]
    assert "cannot see the yellow electrode" in check(obs(missing)).message
    moved = dict(allin, LL=at(LL, dy=120, base=base))
    assert "green electrode has moved" in check(obs(moved)).message
    hand = np.zeros((21, 3)); hand[:, 0] = allin["RA"]["x"] / W; hand[:, 1] = allin["RA"]["y"] / H
    assert "take your hands away" in check(obs(allin, hands=[hand])).message
    still = ecg_exam.make_verify_all(ctx, SPECS, True)
    o = obs(allin); o.body_motion = 0.9
    assert "sit still" in still(o).message
    ctx.ecg_device = devices.SimulatedEcg()
    ctx.ecg_device.leads_connected = lambda: {"RA": True, "LA": False, "LL": True}
    assert "yellow electrode is not touching" in check(obs(allin)).message


# ---- the exam, the devices and the saved record -----------------------------------------------------------
def test_exam_steps():
    ctx = ExamContext(CONFIG, "s", Capturer(CONFIG, "s"))
    steps = EXAMS["ecg"]["build"](ctx)
    assert [s.id for s in steps] == ["position", "place_ra", "place_la", "place_ll", "check", "record"]
    assert steps[1].needs == ("pose", "hand", "electrodes") and steps[5].hold_s == CONFIG.ecg_record_s
    assert isinstance(ctx.ecg_device, devices.NullEcg)


def test_simulated_device_is_labelled_and_shaped_like_a_recording():
    rec = devices.SimulatedEcg().recent(4)
    assert rec["sample_rate_hz"] == 250 and set(rec["leads"]) == {"I", "II", "III"} and "simulated" in rec["units"]
    assert len(rec["leads"]["II"]) == 1000 and max(rec["leads"]["II"]) > 0.8


def run_record(tmp_path, simulated):
    cfg = Config(capture_dir=tmp_path / "r", ecg_trigger_log=tmp_path / "triggers.jsonl",
                 use_simulated_ecg=simulated, ecg_record_s=2.0)
    import phcc.exams.ecg as mod
    old = mod.CONFIG
    mod.CONFIG = cfg
    try:
        store = Store(tmp_path / "db.sqlite3"); session = store.new_session()
        ctx = ExamContext(cfg, session, Capturer(cfg, session))
        steps = mod.ecg_steps(ctx)
        base = obs()
        allin = {s["name"]: at(s, base=base) for s in SPECS}
        o = obs(allin)
        o.frame_full = textured(1280, 720)
        photo = steps[4].acquire(o)
        rec = steps[5].acquire(o)
        return cfg, store, ctx, photo, rec
    finally:
        mod.CONFIG = old


def test_without_a_device_the_record_says_not_recorded(tmp_path):
    cfg, store, ctx, photo, rec = run_record(tmp_path, simulated=False)
    assert photo.ok and photo.data["label"] == "ecg_placement"
    assert rec.ok and rec.data["recorded"] is False and rec.data["verified"] is False and "not connected" in rec.data["summary"]
    wf = Workflow("ecg", "ECG electrodes", [Step("record", "R", "go", lambda o: Verdict(State.CORRECT), 0.0, output="ecg")], cfg,
                  lambda: 0.0, store.log)
    wf.start(); wf.results += [dict(photo.data, step="check"), dict(rec.data, step="record")]; wf._complete_step()
    res = results.finalize(wf, ctx, store, [], cfg)
    sdir = cfg.capture_dir / ctx.session
    assert (sdir / "images" / "ecg_placement.jpg").exists() and (sdir / "data" / "ecg.json").exists()
    m = [x for x in res["measurements"] if x["type"] == "ecg"][0]
    assert m["recorded"] is False and m["placement_confirmed_by_camera"] is True
    assert "ecg_not_recorded" in res["flags"]
    snap = wf.snapshot()
    assert all("waveform" not in (r["data"] or {}) for r in snap["results"])


def test_simulated_recording_is_flagged_and_saved_with_waveform(tmp_path):
    cfg, store, ctx, photo, rec = run_record(tmp_path, simulated=True)
    assert rec.data["recorded"] and rec.data["simulated"] and rec.data["summary"].startswith("SIMULATED")
    wf = Workflow("ecg", "ECG electrodes", [Step("record", "R", "go", lambda o: Verdict(State.CORRECT), 0.0)], cfg, lambda: 0.0, store.log)
    wf.start(); wf.results.append(dict(rec.data, step="record")); wf._complete_step()
    res = results.finalize(wf, ctx, store, [], cfg)
    saved = json.loads((cfg.capture_dir / ctx.session / "data" / "ecg.json").read_text())
    assert saved["waveform"]["leads"]["II"] and "ecg_simulated_test_data" in res["flags"]
    assert [x for x in res["measurements"] if x["type"] == "ecg"][0]["leads"] == ["I", "II", "III"]


# ---- limbs mode & backend acquisition trigger ------------------------------------------------------------
def limb_pose(vis=0.9):
    p = pose(vis=vis)
    p[14] = [0.28, 0.45, 0, vis]   # right elbow
    p[16] = [0.22, 0.62, 0, vis]   # right wrist
    p[13] = [0.72, 0.45, 0, vis]   # left elbow
    p[15] = [0.78, 0.62, 0, vis]   # left wrist
    p[25] = [0.60, 0.72, 0, vis]   # left knee
    p[27] = [0.62, 0.90, 0, vis]   # left ankle
    return p


def test_limb_site_circle_and_pick_attach_verifiers():
    specs = CONFIG.ecg_limb_electrodes
    o = Observation(pose=limb_pose(), width=W, height=H, electrodes={}, hands=[], quality=GOOD_Q, timestamp=1.0)
    ra_c = ecg.site_circle(o, specs[0])
    la_c = ecg.site_circle(o, specs[1])
    ll_c = ecg.site_circle(o, specs[2])
    assert ra_c[0] < la_c[0] and ll_c[1] > la_c[1]

    pick_ra = ecg_exam.make_verify_pick_limb(specs, 0)
    assert pick_ra(o).state == State.NOT_STARTED
    assert "yellow electrode" in pick_ra(Observation(pose=limb_pose(), width=W, height=H,
                                                   electrodes={"LA": {"x": 300, "y": 200, "area": 300}},
                                                   hands=[], quality=GOOD_Q, timestamp=1.0)).message
    assert pick_ra(Observation(pose=limb_pose(), width=W, height=H,
                               electrodes={"RA": {"x": 300, "y": 200, "area": 300}},
                               hands=[], quality=GOOD_Q, timestamp=1.0)).state == State.CORRECT

    # Already-placed red electrode should not trigger a wrong-colour error when picking yellow
    pick_la = ecg_exam.make_verify_pick_limb(specs, 1)
    assert pick_la(Observation(pose=limb_pose(), width=W, height=H,
                               electrodes={"RA": {"x": ra_c[0], "y": ra_c[1], "area": 300}},
                               hands=[], quality=GOOD_Q, timestamp=1.0)).state == State.NOT_STARTED

    # Attach check: missing limb landmark -> UNCERTAIN; inside ring -> CORRECT
    attach_ll = ecg_exam.make_verify_attach_limb(specs, 2)
    no_ankle = Observation(pose=pose(), width=W, height=H, electrodes={}, hands=[], quality=GOOD_Q, timestamp=1.0)
    assert attach_ll(no_ankle).state == State.UNCERTAIN and "left ankle" in attach_ll(no_ankle).message

    placed = {}
    attach_ra = ecg_exam.make_verify_attach_limb(specs, 0, placed)
    good_ra = Observation(pose=limb_pose(), width=W, height=H,
                          electrodes={"RA": {"x": ra_c[0], "y": ra_c[1], "area": 350}},
                          hands=[], quality=GOOD_Q, timestamp=1.0)
    assert attach_ra(good_ra).state == State.CORRECT and "RA" in placed

    off_ra = Observation(pose=limb_pose(), width=W, height=H,
                         electrodes={"RA": {"x": ra_c[0], "y": ra_c[1] + 90, "area": 350}},
                         hands=[], quality=GOOD_Q, timestamp=1.0)
    off_ra_v = attach_ra(off_ra)
    assert off_ra_v.state == State.INCORRECT and "higher" in off_ra_v.message


def test_limbs_mode_steps_and_backend_trigger_storage(tmp_path):
    cfg = Config(capture_dir=tmp_path / "r", ecg_trigger_log=tmp_path / "ecg_triggers.jsonl",
                 ecg_limb_wait_s=2.0, use_simulated_ecg=False)
    import phcc.exams.ecg as mod
    old = mod.CONFIG
    mod.CONFIG = cfg
    try:
        store = Store(tmp_path / "db.sqlite3"); session = store.new_session()
        ctx = ExamContext(cfg, session, Capturer(cfg, session), ecg_mode="limbs", patient_id="P-LIMB")
        steps = mod.ecg_steps(ctx)
        assert [s.id for s in steps] == ["pick_ra", "attach_ra", "pick_la", "attach_la", "pick_ll", "attach_ll", "record"]

        # Test the wait/trigger guided step end-to-end
        now = [0.0]
        wf = Workflow("ecg", "ECG electrodes", [steps[-1]], cfg, lambda: now[0], store.log)
        wf.start()
        o = Observation(width=W, height=H, quality=GOOD_Q, timestamp=0.0)
        snap = wf.update(o)
        assert snap["state"] == "CORRECT" and "Taking ECG data" in snap["message"]
        triggers = ecg.read_triggers(cfg)
        assert len(triggers) == 1 and triggers[0]["event"] == "acquisition_started" and triggers[0]["mode"] == "limbs"

        now[0] = 2.1
        snap = wf.update(o)
        assert wf.status == "completed"
        triggers = ecg.read_triggers(cfg)
        assert [t["event"] for t in triggers] == ["acquisition_started", "acquisition_completed"]
        assert triggers[1]["patient_id"] == "P-LIMB"

        res = results.finalize(wf, ctx, store, [], cfg, patient_id="P-LIMB")
        m = [x for x in res["measurements"] if x["type"] == "ecg"][0]
        assert m["mode"] == "limbs" and m["trigger"]["trigger_file"] == "data/ecg_triggers.jsonl"
    finally:
        mod.CONFIG = old


def test_left_ankle_step_uses_animated_timer_and_auto_passes(tmp_path):
    cfg = Config(capture_dir=tmp_path / "r", ecg_trigger_log=tmp_path / "ecg_triggers.jsonl",
                 ecg_ankle_wait_s=3.0, ecg_limb_wait_s=1.0)
    import phcc.exams.ecg as mod
    old = mod.CONFIG
    mod.CONFIG = cfg
    try:
        store = Store(tmp_path / "db.sqlite3"); session = store.new_session()
        ctx = ExamContext(cfg, session, Capturer(cfg, session), ecg_mode="limbs", triage_reason="chest_heart")
        steps = mod.ecg_steps(ctx)
        ankle_step, rec_step = steps[5], steps[6]
        assert ankle_step.id == "attach_ll" and ankle_step.needs == ()

        now = [0.0]
        wf = Workflow("ecg", "ECG electrodes", [ankle_step, rec_step], cfg, lambda: now[0], store.log)
        wf.start()
        o = Observation(width=W, height=H, quality=GOOD_Q, timestamp=0.0)
        snap = wf.update(o)
        assert snap["state"] == "CORRECT"
        assert snap["guide"]["kind"] == "ecg_ankle" and snap["guide"]["remaining"] == 3

        now[0] = 3.1
        snap = wf.update(o)
        assert wf.step.id == "record" and snap["guide"]["kind"] == "ecg_acquire"

        wf.update(o)
        now[0] = 4.2
        wf.update(o)
        assert wf.status == "completed"
        res = results.finalize(wf, ctx, store, [], cfg)
        assert res["triage_reason"] == "chest_heart"
        ecg_doc = json.loads((tmp_path / "r" / session / "data" / "ecg.json").read_text())
        assert ecg_doc["placement"]["LL"]["verification"] == "instruction_timer_only"
    finally:
        mod.CONFIG = old


def test_triage_options_reference_valid_exams():
    from phcc.exams import TRIAGE_OPTIONS
    by_id = {o["id"]: o for o in TRIAGE_OPTIONS}
    assert "fever" in by_id and "headache" in by_id and "all" in by_id
    assert by_id["fever"]["exams"] == ["oral", "breathing"]
    assert by_id["headache"]["exams"] == ["eye", "breathing"]
    for opt in TRIAGE_OPTIONS:
        assert opt["exams"] and all(eid in EXAMS for eid in opt["exams"])

