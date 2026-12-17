import dataclasses
import numpy as np
import cv2

from phcc import oral, quality
from phcc.acquisition import Capturer, AcquireResult
from phcc.coaching import FaceTracker
from phcc.config import CONFIG, Config
from phcc.exams import oral as oral_exam
from phcc.exams.common import face_framing
from phcc.notify import AssistNotifier
from phcc.observation import Observation
from phcc.workflow import Workflow, Step, State, Verdict

GOOD_Q = {"brightness": 120.0, "contrast": 50.0, "sharpness": 100.0}


def face(cx=0.5, width=0.3, yaw=0.5, cy=0.5):
    f = np.zeros((478, 3))
    f[234] = [cx - width / 2, cy, 0]
    f[454] = [cx + width / 2, cy, 0]
    f[1] = [f[234][0] + yaw * width, cy, 0]
    return f


def mouth_face(open_gap=0.1, width=0.3):
    """A face with lip landmarks laid out so open_ratio, framing and ROI can be tested."""
    f = face(width=width)
    f[10] = [0.5, 0.2, 0]; f[152] = [0.5, 0.8, 0]          # face height 0.6
    mid = 0.62
    for i in oral.LIPS_OUTER + oral.LIPS_INNER:
        f[i] = [0.5, mid, 0]
    f[61] = [0.42, mid, 0]; f[291] = [0.58, mid, 0]
    f[13] = [0.5, mid - open_gap * 0.6 / 2, 0]; f[14] = [0.5, mid + open_gap * 0.6 / 2, 0]
    f[17] = [0.5, mid + 0.04, 0]
    return f


# ---- coaching --------------------------------------------------------------------------------
def feed(tracker, widths, dt=0.2, start=0.0):
    obs = None
    for i, w in enumerate(widths):
        obs = Observation(face=face(width=w), timestamp=start + i * dt)
        tracker.update(obs)
    return obs


def test_moving_away_detected_and_spoken():
    t = FaceTracker()
    obs = feed(t, [0.30, 0.29, 0.27, 0.25, 0.23, 0.21, 0.19])
    assert obs.distance_trend == "away"
    obs.face = face(width=0.08)
    v = face_framing(obs, 0.10, 0.55)
    assert v.state == State.INCORRECT and "moving away" in v.message


def test_standing_still_far_gives_plain_move_closer():
    t = FaceTracker()
    obs = feed(t, [0.08] * 8)
    assert obs.distance_trend == "steady"
    assert face_framing(obs, 0.10, 0.55).message.startswith("Please move a little closer")


def test_getting_too_close_message():
    t = FaceTracker()
    obs = feed(t, [0.40, 0.44, 0.48, 0.52, 0.56, 0.60, 0.64])
    assert obs.distance_trend == "closer"
    assert "too close" in face_framing(obs, 0.10, 0.55).message


def test_moved_out_of_view_message():
    t = FaceTracker()
    feed(t, [0.3] * 5)
    gone = Observation(face=None, timestamp=1.5)
    t.update(gone)
    assert gone.face_lost_recently
    assert "moved out of view" in face_framing(gone, 0.1, 0.55).message
    late = Observation(face=None, timestamp=10.0)
    t.update(late)
    assert "moved out of view" not in face_framing(late, 0.1, 0.55).message


def test_motion_measured():
    t = FaceTracker()
    for i in range(6):
        f = face(); f[1][0] += 0.05 * (i % 2)
        o = Observation(face=f, timestamp=i * 0.1); t.update(o)
    assert o.motion > CONFIG.max_motion


# ---- mouth and tongue verification -------------------------------------------------------------
def test_mouth_verifier():
    f = mouth_face(open_gap=0.1)
    o = Observation(face=f, mouth_open=oral.open_ratio(f))
    assert oral_exam.verify_mouth(o).state == State.CORRECT
    f2 = mouth_face(open_gap=0.0); o2 = Observation(face=f2, mouth_open=oral.open_ratio(f2))
    assert "open your mouth" in oral_exam.verify_mouth(o2).message
    f3 = mouth_face(open_gap=0.04); o3 = Observation(face=f3, mouth_open=oral.open_ratio(f3))
    assert "wider" in oral_exam.verify_mouth(o3).message
    o.motion = 0.5
    assert "hold still" in oral_exam.verify_mouth(o).message
    far = Observation(face=mouth_face(width=0.12), mouth_open=0.1)
    assert "closer" in oral_exam.verify_mouth(far).message


def test_tongue_verifier():
    f = mouth_face()
    o = Observation(face=f, mouth_open=0.1, tongue_fraction=0.7)
    assert oral_exam.verify_tongue(o).state == State.CORRECT
    o.tongue_fraction = 0.05
    assert "tongue" in oral_exam.verify_tongue(o).message
    o.mouth_open = 0.0
    assert "open your mouth" in oral_exam.verify_tongue(o).message


def test_tongue_fraction_colour_cue():
    h, w = 360, 640
    img = np.full((h, w, 3), (150, 170, 210), np.uint8)            # skin-like (BGR)
    f = mouth_face()
    f[205] = [0.3, 0.5, 0]; f[425] = [0.7, 0.5, 0]
    f[oral.CHIN] = [0.5, 0.95, 0]
    low = oral.tongue_fraction(img, f)
    x0, x1 = int(0.42 * w), int(0.58 * w)
    y0 = int((0.62 + 0.04) * h) + 2
    img[y0:y0 + 40, x0:x1] = (90, 80, 200)                         # red-pink tongue
    high = oral.tongue_fraction(img, f)
    assert low < 0.1 and high > 0.5


# ---- capture ----------------------------------------------------------------------------------
def textured(w=1280, h=720, mean=120):
    rng = np.random.default_rng(1)
    blocks = rng.integers(0, 255, (h // 8 + 1, w // 8 + 1), dtype=np.uint8)      # 8 px blocks survive resizing
    g = cv2.resize(blocks, (w, h), interpolation=cv2.INTER_NEAREST)
    g = cv2.convertScaleAbs(g, alpha=0.6, beta=mean - 76)
    return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)


def test_capture_accepts_good_and_rejects_dark(tmp_path):
    cfg = Config(capture_dir=tmp_path)
    cap = Capturer(cfg, "s1")
    f = mouth_face(open_gap=0.1, width=0.3)
    good = Observation(face=f, frame_full=textured(), mouth_open=0.17, face_width=0.3)
    r = cap.capture(good, "mouth", "mouth")
    assert r.ok and r.data["attempt"] == 1
    assert (tmp_path / "s1" / "attempts" / "mouth_try1_crop.jpg").exists() and (tmp_path / "s1" / "attempts" / "mouth_try1.json").exists()
    dark = Observation(face=f, frame_full=textured(mean=15), mouth_open=0.17)
    r2 = cap.capture(dark, "mouth", "mouth")
    assert not r2.ok and "dark" in r2.message and r2.data["attempt"] == 2
    assert (tmp_path / "s1" / "attempts" / "mouth_try2.json").exists()            # rejected attempts are recorded too


def test_capture_rejects_small_roi(tmp_path):
    cap = Capturer(Config(capture_dir=tmp_path), "s2")
    small = Observation(face=mouth_face(), frame_full=textured(320, 180), mouth_open=0.1)
    r = cap.capture(small, "mouth", "mouth")
    assert not r.ok and "closer" in r.message


def test_capture_without_face():
    assert not Capturer(CONFIG, "x").capture(Observation(), "mouth", "mouth").ok


# ---- workflow with acquisition -----------------------------------------------------------------
class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def advance(self, s): self.t += s


def test_rejected_capture_retries_then_offers_help():
    results = [AcquireResult(False, "blurry", {"label": "m", "attempt": i}) for i in (1, 2, 3)]
    results.append(AcquireResult(True, "", {"label": "m", "attempt": 4, "url": "/x", "quality": {}}))
    it = iter(results)
    step = Step("m", "M", "do", lambda o: Verdict(State.CORRECT), 0.5, acquire=lambda o: next(it))
    clock, ev = Clock(), []
    wf = Workflow("e", "E", [step], Config(), clock, lambda k, p: ev.append(k))
    wf.start()
    o = Observation(quality=GOOD_Q)
    for _ in range(3):
        wf.update(o); clock.advance(0.6); wf.update(o)         # hold completes -> capture rejected
        clock.advance(3)                                         # past the cooldown
    assert wf.snapshot()["assist_offered"] and ev.count("capture_rejected") == 3
    wf.update(o); clock.advance(0.6); snap = wf.update(o)
    assert snap["status"] == "completed" and snap["results"][0]["attempt"] == 4


# ---- call staff trigger -------------------------------------------------------------------------
def test_notifier_fires_everything(tmp_path):
    cfg = Config(assist_log=tmp_path / "a.jsonl", assist_beep=False)
    n, seen = AssistNotifier(cfg), []
    n.register_handler(seen.append)
    req = n.trigger({"exam": "oral", "step": "mouth"})
    assert seen and seen[0]["id"] == req["id"]
    assert n.open_requests()[0]["step"] == "mouth"
    assert (tmp_path / "a.jsonl").read_text().count("\n") == 1
    assert n.acknowledge(req["id"])["status"] == "acknowledged"
    assert n.open_requests() == [] and n.acknowledge(req["id"]) is None


def test_handler_error_does_not_break(tmp_path):
    n = AssistNotifier(Config(assist_log=tmp_path / "a.jsonl", assist_beep=False))
    n.register_handler(lambda r: 1 / 0)
    assert n.trigger({"x": 1})["status"] == "open"
