import numpy as np
from phcc.config import Config
from phcc.observation import Observation
from phcc.workflow import Workflow, Step, State, Verdict

GOOD_Q = {"brightness": 120.0, "contrast": 50.0, "sharpness": 100.0}


class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def advance(self, s): self.t += s


def make(verdicts, hold=1.0, cfg=None):
    """verdicts: mutable list holder; step verify returns whatever is in box['v']."""
    box = {"v": Verdict(State.NOT_STARTED, "look at camera")}
    steps = [Step("a", "A", "do a", lambda o: box["v"], hold),
             Step("b", "B", "do b", lambda o: box["v"], hold)]
    clock, events = Clock(), []
    wf = Workflow("t", "T", steps, cfg or Config(), clock, lambda k, p: events.append((k, p)))
    wf.start()
    return wf, box, clock, events


def obs(q=GOOD_Q):
    return Observation(quality=q)


def test_detecting_window_then_not_started():
    wf, box, clock, _ = make(None)
    assert wf.update(obs())["state"] == "DETECTING"
    clock.advance(2)
    assert wf.update(obs())["state"] == "NOT_STARTED"


def test_step_needs_sustained_hold():
    wf, box, clock, ev = make(None, hold=1.0)
    box["v"] = Verdict(State.CORRECT, "ok")
    wf.update(obs()); clock.advance(0.5)
    snap = wf.update(obs())
    assert snap["state"] == "CORRECT" and snap["step_index"] == 0 and 0.4 < snap["progress"] < 0.6
    clock.advance(0.6)
    assert wf.update(obs())["step_index"] == 1
    assert ("step_completed", {"step": "a", "broken_holds": 0, "note": None}) in ev


def test_broken_hold_resets():
    wf, box, clock, ev = make(None, hold=1.0)
    box["v"] = Verdict(State.CORRECT); wf.update(obs()); clock.advance(0.8)
    box["v"] = Verdict(State.INCORRECT, "adjust"); wf.update(obs())
    box["v"] = Verdict(State.CORRECT); clock.advance(0.5); wf.update(obs()); clock.advance(1.1)
    snap = wf.update(obs())
    assert snap["step_index"] == 1
    assert ("step_completed", {"step": "a", "broken_holds": 1, "note": None}) in ev


def test_bad_quality_is_uncertain_not_incorrect():
    wf, box, clock, _ = make(None)
    box["v"] = Verdict(State.CORRECT)
    clock.advance(2)
    snap = wf.update(obs({"brightness": 10.0, "contrast": 50.0, "sharpness": 100.0}))
    assert snap["state"] == "UNCERTAIN" and "dark" in snap["message"]
    assert snap["step_index"] == 0


def test_full_exam_completes():
    wf, box, clock, ev = make(None, hold=0.5)
    box["v"] = Verdict(State.CORRECT)
    for _ in range(10):
        wf.update(obs()); clock.advance(0.6)
    snap = wf.snapshot()
    assert snap["status"] == "completed" and snap["state"] == "COMPLETED"
    assert all(s["done"] for s in snap["steps"])
    assert ev[-1][0] == "exam_completed"


def test_reprompt_does_not_spam():
    wf, box, clock, _ = make(None)
    box["v"] = Verdict(State.INCORRECT, "move closer")
    clock.advance(2); wf.update(obs()); first = wf.speak_id
    clock.advance(1); wf.update(obs())
    assert wf.speak_id == first                       # same message, not repeated yet
    clock.advance(8); wf.update(obs())
    assert wf.speak_id == first + 1                   # repeated after reprompt_s


def test_escalation_offers_assistance():
    wf, box, clock, ev = make(None)
    box["v"] = Verdict(State.INCORRECT, "adjust")
    clock.advance(31); snap = wf.update(obs())
    assert snap["assist_offered"] is True
    assert any(k == "assist_offered" for k, _ in ev)


def test_stop_and_assist_events():
    wf, box, clock, ev = make(None)
    wf.request_assist(); assert wf.snapshot()["assist_requested"] is True
    wf.stop(); assert wf.snapshot()["status"] == "stopped"
