import math
import numpy as np
import cv2

from phcc.breathing import BreathingGuide, ChestSignal, CycleCounter
from phcc.coaching import BodyTracker
from phcc.config import Config
from phcc.exams import breathing as bex
from phcc.observation import Observation
from phcc.workflow import GuideUpdate, State, Step, Verdict, Workflow
from phcc.acquisition import AcquireResult

GOOD_Q = {"brightness": 120.0, "contrast": 50.0, "sharpness": 100.0}


def pose(sw=0.34, tilt=0.0, nose_dx=0.0, vis=0.9, cy=0.40):
    p = np.zeros((33, 4))
    p[11] = [0.5 - sw / 2, cy - tilt / 2, 0, vis]
    p[12] = [0.5 + sw / 2, cy + tilt / 2, 0, vis]
    p[0] = [0.5 + nose_dx, cy - 0.2, 0, vis]
    return p


# ---- posture --------------------------------------------------------------------------------
def test_sit_verifier():
    ok = lambda **k: bex.verify_sit(Observation(pose=pose(**k)))
    assert ok().state == State.CORRECT
    assert "closer" in ok(sw=0.15).message
    assert "back" in ok(sw=0.8).message
    assert "level" in ok(tilt=0.1).message
    assert "middle" in ok(nose_dx=0.2).message
    assert "chest" in ok(cy=0.85).message
    assert ok(vis=0.2).state == State.UNCERTAIN


def test_sit_moving_away_message():
    t = BodyTracker()
    for i, sw in enumerate([0.30, 0.29, 0.27, 0.25, 0.23, 0.21, 0.20]):
        o = Observation(pose=pose(sw=sw), timestamp=i * 0.2); t.update(o)
    assert o.body_trend == "away"
    o.pose = pose(sw=0.18)
    assert "moving away" in bex.verify_sit(o).message


# ---- counting --------------------------------------------------------------------------------
def test_cycle_counter_on_synthetic_signal():
    rng = np.random.default_rng(0)
    c, t = CycleCounter(min_amp=0.5), 0.0
    while t < 100:
        c.update(t, 3 * math.sin(2 * math.pi * 0.1 * t) + rng.normal(0, 0.3)); t += 0.1
    assert 9 <= c.count <= 10 and c.valid


def test_flat_signal_is_not_counted():
    c = CycleCounter(min_amp=0.5)
    for i in range(300):
        c.update(i * 0.1, 0.02 * math.sin(i))
    assert c.count == 0 and not c.valid


def moving_chest_frames(n_frames, hz=10, period=10.0, amp=6):
    """Textured 640x360 frames; only the chest band moves up and down (head and background stay still)."""
    rng = np.random.default_rng(3)
    blocks = rng.integers(0, 255, (360 // 6 + 1, 640 // 6 + 1), dtype=np.uint8)
    base = cv2.resize(blocks, (640, 360), interpolation=cv2.INTER_NEAREST)
    base = cv2.GaussianBlur(base, (5, 5), 0)
    y0, y1 = 150, 280
    for k in range(n_frames):
        shift = int(round(-amp * math.sin(2 * math.pi * (k / hz) / period)))    # up = negative rows = breathing in
        f = base.copy()
        f[y0:y1] = np.roll(base[y0:y1], shift, axis=0)
        yield k / hz, cv2.cvtColor(f, cv2.COLOR_GRAY2BGR)


def test_full_chain_counts_guided_breaths():
    cfg = Config(breath_cycles=5, breath_in_s=5.0, breath_out_s=5.0, breath_prep_s=3.0)
    guide = BreathingGuide(cfg, 1, None, bex.verify_sit)
    done = None
    for t, frame in moving_chest_frames(int((3 + 5 * 10 + 3) * 10)):
        obs = Observation(pose=pose(), frame=frame, timestamp=t, quality=GOOD_Q)
        up = guide.update(obs, t, True, "")
        if up.done:
            done = up
            break
    assert done is not None, "guide never finished"
    d = done.result.data
    assert d["verified"] and abs(d["observed_cycles"] - 5) <= 2, d
    assert done.result.ok


def test_guide_pauses_when_patient_leaves_and_resumes():
    cfg = Config(breath_cycles=5, breath_prep_s=1.0)
    guide = BreathingGuide(cfg, 1, None, bex.verify_sit)
    frames = moving_chest_frames(400)
    speaks, paused_seen = [], False
    for t, frame in frames:
        away = 8 <= t < 14
        obs = Observation(pose=None if away else pose(), frame=frame, timestamp=t, quality=GOOD_Q)
        up = guide.update(obs, t, True, "")
        speaks.append(up.speak)
        paused_seen |= guide.ui()["paused"]
        if up.done:
            break
    assert paused_seen
    assert any("pause" in s.lower() for s in speaks) and any("continue" in s.lower() for s in speaks)


def test_unverified_first_try_retries_and_second_try_is_saved_flagged():
    cfg = Config(breath_cycles=3, breath_in_s=2.0, breath_out_s=2.0, breath_prep_s=1.0)
    for attempt, expect_ok in ((1, False), (2, True)):
        guide = BreathingGuide(cfg, attempt, None, bex.verify_sit)
        flat = np.full((360, 640, 3), 120, np.uint8)
        res = None
        for k in range(400):
            t = k / 10
            up = guide.update(Observation(pose=pose(), frame=flat, timestamp=t, quality=GOOD_Q), t, True, "")
            if up.done:
                res = up.result; break
        assert res.ok is expect_ok and res.data["verified"] is False


# ---- engine with a guided step -----------------------------------------------------------------
class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def advance(self, s): self.t += s


class Fake:
    def __init__(self, attempt): self.attempt, self.n = attempt, 0
    def update(self, obs, now, ok, msg):
        self.n += 1
        if self.n < 3:
            return GuideUpdate(State.CORRECT, "go", 0.3, "Breathe in")
        good = self.attempt >= 2
        return GuideUpdate(State.COMPLETED if good else State.UNCERTAIN, "" if good else "try again", 1.0, "", True,
                           AcquireResult(good, "" if good else "try again", {"label": "breathing", "attempt": self.attempt, "summary": "ok"}))
    def ui(self): return {"active": True, "phase": "in"}


def test_engine_runs_guided_step_with_retry():
    step = Step("b", "B", "do", lambda o: Verdict(State.CORRECT), 0.0, controller=lambda a: Fake(a))
    clock, ev = Clock(), []
    wf = Workflow("e", "E", [step], Config(), clock, lambda k, p: ev.append(k))
    wf.start()
    o = Observation(quality=GOOD_Q)
    for _ in range(3):
        wf.update(o)
    assert wf.snapshot()["guide"]["phase"] == "in" and "capture_rejected" in ev
    clock.advance(4)                                   # past the cooldown
    for _ in range(3):
        snap = wf.update(o)
    assert snap["status"] == "completed" and snap["results"][0]["attempt"] == 2


def test_report_data_and_live_level():
    cfg = Config(breath_cycles=5, breath_in_s=5.0, breath_out_s=5.0, breath_prep_s=3.0)
    guide = BreathingGuide(cfg, 1, None, bex.verify_sit)
    lives, done = [], None
    for t, frame in moving_chest_frames(700):
        up = guide.update(Observation(pose=pose(), frame=frame, timestamp=t, quality=GOOD_Q), t, True, "")
        lives.append(guide.ui()["live"])
        if up.done:
            done = up
            break
    d = done.result.data
    assert 0.0 <= min(lives) and max(lives) <= 1.0 and max(lives) - min(lives) > 0.5      # the live circle really moves
    assert len(d["series"]["t"]) == len(d["series"]["v"]) > 100
    assert d["series"]["t"][-1] <= 5 * 10 + 0.5                                       # active time, not wall time
    assert [b["n"] for b in d["breaths"]] == list(range(1, d["observed_cycles"] + 1))
    assert d["breaths"][0]["interval"] is None and all(b["interval"] > 1.4 for b in d["breaths"][1:])
    assert d["guide"] == {"in_s": 5.0, "out_s": 5.0, "cycles": 5}
