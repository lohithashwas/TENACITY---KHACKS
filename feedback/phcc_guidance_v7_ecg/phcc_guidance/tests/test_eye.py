import numpy as np

from phcc import eye
from phcc.acquisition import Capturer
from phcc.config import Config, CONFIG
from phcc.context import ExamContext
from phcc.exams import EXAMS
from phcc.exams import eye as eye_exam
from phcc.observation import Observation
from phcc.workflow import State, Step, Verdict, Workflow

from .test_wave1 import face as flat_face, textured

GOOD_Q = {"brightness": 120.0, "contrast": 50.0, "sharpness": 100.0}


def face478(width=0.3):
    f = np.zeros((478, 3))
    base = flat_face(width=width)
    f[1], f[234], f[454] = base[1], base[234], base[454]
    return f


def eyes_face(iris_dx=0.0, iris_dy=0.0, lid_gap=0.03):
    """Synthetic face mesh with both eyes laid out; iris offset moves the irises."""
    f = face478()
    cy = 0.4
    f[eye.R_OUT] = [0.38, cy, 0]; f[eye.R_IN] = [0.46, cy, 0]
    f[eye.L_IN] = [0.54, cy, 0]; f[eye.L_OUT] = [0.62, cy, 0]
    f[eye.R_UP] = [0.42, cy - lid_gap / 2, 0]; f[eye.R_LO] = [0.42, cy + lid_gap / 2, 0]
    f[eye.L_UP] = [0.58, cy - lid_gap / 2, 0]; f[eye.L_LO] = [0.58, cy + lid_gap / 2, 0]
    f[eye.R_IRIS] = [0.42 + iris_dx, cy + iris_dy, 0]
    f[eye.L_IRIS] = [0.58 + iris_dx, cy + iris_dy, 0]
    f[eye.R_BROW] = [0.42, cy - 0.06, 0]; f[eye.L_BROW] = [0.58, cy - 0.06, 0]
    f[eye.CHIN] = [0.5, 0.8, 0]
    return f


def features(face):
    o = Observation(face=face, width=1280, height=720)
    eye.compute_features(o)
    return o


def test_features_follow_iris():
    a, b = features(eyes_face(-0.02)), features(eyes_face(0.02))
    assert b.eye_feat[0] > a.eye_feat[0] + 0.3          # iris moved toward the second corner
    c, d = features(eyes_face(iris_dy=-0.005)), features(eyes_face(iris_dy=0.005))
    assert d.eye_feat[1] > c.eye_feat[1]
    assert abs(features(eyes_face(lid_gap=0.03)).eye_open - 0.211) < 0.01
    assert features(eyes_face(lid_gap=0.004)).eye_open < CONFIG.eye_open_min     # blink


def test_estimator_recovers_mapping():
    rng = np.random.default_rng(0)
    t = rng.uniform(0.1, 0.9, (200, 2))
    f = np.column_stack([0.3 + 0.4 * t[:, 0], 0.35 + 0.3 * t[:, 1], np.full(200, .5), np.full(200, .45)])
    f[:, :2] += rng.normal(0, 0.005, (200, 2))
    est = eye.GazeEstimator(); est.fit(f, t)
    err = np.mean([np.hypot(*(np.array(est.predict(f[i])) - t[i])) for i in range(200)])
    assert err < 0.05


def run_calibration(map_fn, attempt=1, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    ctx = ExamContext(CONFIG, "s", None, eye.GazeEstimator())
    cal = eye.EyeCalibration(CONFIG, attempt, ctx)
    pts, t, up = CONFIG.eye_calib_points, 0.0, None
    face = face478()
    while t < 60:
        i = min(cal.idx, len(pts) - 1)
        feat = map_fn(pts[i], rng) + rng.normal(0, noise, 4)
        obs = Observation(face=face, eye_feat=feat, eye_open=0.3, quality=GOOD_Q, timestamp=t, face_width=0.3)
        up = cal.update(obs, t, True, "")
        if up.done:
            return ctx, up
        t += 0.1
    raise AssertionError("calibration never finished")


def clean_map(p, rng):
    return np.array([0.3 + 0.4 * p[0], 0.35 + 0.3 * p[1], 0.5, 0.45])


def test_calibration_succeeds_on_consistent_eyes():
    ctx, up = run_calibration(clean_map, noise=0.003)
    assert up.result.ok and up.result.data["verified"] and ctx.gaze.usable
    assert up.result.data["mean_error"] < 0.08 and up.result.data["points_used"] == 9


def test_calibration_fails_on_random_eyes_then_second_try_is_accepted_but_unusable():
    rnd = lambda p, rng: rng.uniform(0.2, 0.8, 4)
    ctx, up = run_calibration(rnd, attempt=1)
    assert not up.result.ok and "try the dots again" in up.result.message
    ctx2, up2 = run_calibration(rnd, attempt=2)
    assert up2.result.ok and not up2.result.data["verified"] and not ctx2.gaze.usable


def test_calibration_pauses_when_face_lost():
    ctx = ExamContext(CONFIG, "s", None, eye.GazeEstimator())
    cal = eye.EyeCalibration(CONFIG, 1, ctx)
    face = face478()
    for k in range(10):
        cal.update(Observation(face=face, eye_feat=clean_map((.5, .5), None), eye_open=.3, quality=GOOD_Q, timestamp=k * .1), k * .1, True, "")
    idx = cal.idx
    up = cal.update(Observation(face=None, timestamp=5.0), 5.0, True, "")
    assert "face" in up.message.lower() or "camera" in up.message.lower()
    assert cal.idx == idx
    assert cal.ui()["target"] == list(CONFIG.eye_calib_points[idx])


# ---- verification --------------------------------------------------------------------------------
def usable_ctx():
    ctx = ExamContext(CONFIG, "s", None, eye.GazeEstimator())
    ctx.gaze.usable = True
    return ctx


def test_gaze_verifier_messages():
    ctx = usable_ctx()
    v = eye_exam.make_verify_gaze(ctx, (0.88, 0.5))
    base = dict(face=face478(), eye_open=0.3, quality=GOOD_Q, gaze_disp=0.01)
    assert v(Observation(gaze=(0.86, 0.52), **base)).state == State.CORRECT
    assert "to the right" in v(Observation(gaze=(0.5, 0.5), **base)).message
    assert "to the left" in eye_exam.make_verify_gaze(ctx, (0.12, 0.5))(Observation(gaze=(0.6, 0.5), **base)).message
    assert "higher" in eye_exam.make_verify_gaze(ctx, (0.5, 0.15))(Observation(gaze=(0.5, 0.55), **base)).message
    assert "lower" in eye_exam.make_verify_gaze(ctx, (0.5, 0.85))(Observation(gaze=(0.5, 0.4), **base)).message
    shaky = dict(base, gaze_disp=0.2)
    assert "without moving" in v(Observation(gaze=(0.88, 0.5), **shaky)).message
    assert "eyes open" in v(Observation(gaze=(0.88, 0.5), **dict(base, eye_open=0.02))).message
    assert v(Observation(gaze=None, **base)).state == State.UNCERTAIN


def test_without_usable_calibration_it_still_guides_head_and_eyes_but_does_not_check_gaze():
    ctx = ExamContext(CONFIG, "s", None, eye.GazeEstimator())
    v = eye_exam.make_verify_gaze(ctx, (0.88, 0.5))
    assert v(Observation(face=face478(), eye_open=0.3, quality=GOOD_Q)).state == State.CORRECT
    assert "eyes open" in v(Observation(face=face478(), eye_open=0.01)).message


# ---- capture ---------------------------------------------------------------------------------------
def test_eye_capture_saves_and_rejects_closed_eyes(tmp_path):
    cap = Capturer(Config(capture_dir=tmp_path), "e1")
    img = textured(1280, 720)
    o = Observation(face=eyes_face(), frame_full=img, width=1280, height=720, face_width=0.3, eye_open=0.3, head_yaw=0.5)
    r = cap.capture_eye(o, "both_centre", "both", {"target": [0.5, 0.5]})
    assert r.ok, r.message
    assert (tmp_path / "e1" / "attempts" / "both_centre_try1_crop.jpg").exists()
    meta = __import__("json").loads((tmp_path / "e1" / "attempts" / "both_centre_try1.json").read_text())
    assert meta["eye"] == "both" and meta["target"] == [0.5, 0.5]
    closed = Observation(face=eyes_face(), frame_full=img, eye_open=0.02)
    assert "eyes were closed" in cap.capture_eye(closed, "x", "both").message
    assert cap.capture_eye(o, "left_eye", "left").ok


def test_eye_box_sides():
    f = eyes_face()
    right = eye.eye_box(f, 1280, 720, "right"); left = eye.eye_box(f, 1280, 720, "left")
    assert right[2] <= left[2] and right[0] < left[0]          # patient's right eye is on the image's left


# ---- workflow bits -----------------------------------------------------------------------------------
class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def advance(self, s): self.t += s


def test_target_in_snapshot_and_grace_suppresses_early_corrections():
    step = Step("t", "T", "look", lambda o: Verdict(State.INCORRECT, "move your eyes"), 1.0, target=(0.1, 0.5), grace_s=1.3)
    clock = Clock()
    wf = Workflow("e", "E", [step], Config(), clock)
    wf.start()
    s0 = wf.update(Observation(quality=GOOD_Q))
    assert s0["target"] == [0.1, 0.5] and s0["state"] == "DETECTING" and s0["message"] == ""
    clock.advance(1.5)
    s1 = wf.update(Observation(quality=GOOD_Q))
    assert s1["state"] == "INCORRECT" and s1["message"] == "move your eyes"


def test_eye_exam_builds_all_steps():
    ctx = ExamContext(CONFIG, "s", Capturer(CONFIG, "s"))
    steps = EXAMS["eye"]["build"](ctx)
    assert [s.id for s in steps] == ["position", "calibrate", "centre", "look_left", "look_right", "look_up", "look_down",
                                      "left_eye", "right_eye"]
    assert steps[1].controller is not None and steps[2].target == (0.5, 0.5) and steps[3].target == (0.12, 0.5)
    assert ctx.gaze is not None
