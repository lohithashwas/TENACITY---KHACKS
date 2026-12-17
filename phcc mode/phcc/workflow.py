"""Generic examination workflow engine: step order, verification states, holds, retries, escalation.

The engine knows nothing about specific exams. Each Step brings its own verify() function that
turns an Observation into a Verdict. The engine applies the shared rules:
  * image-quality gate  -> UNCERTAIN (never INCORRECT) when the picture itself is the problem
  * hold time           -> a step completes only after CORRECT is sustained
  * re-prompting        -> corrections repeat, but not every frame
  * escalation          -> after too long on one step, offer staff help (no endless loops)
"""
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional
import time

from . import quality
from .config import CONFIG, Config
from .observation import Observation


class State(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    DETECTING = "DETECTING"
    CORRECT = "CORRECT"
    INCORRECT = "INCORRECT"
    UNCERTAIN = "UNCERTAIN"
    COMPLETED = "COMPLETED"


@dataclass
class Verdict:
    state: State
    message: str = ""


@dataclass
class GuideUpdate:
    """What a guided (timed, interactive) step reports back to the engine on each tick."""
    state: "State"
    message: str = ""
    progress: float = 0.0
    speak: str = ""
    done: bool = False
    result: object = None       # AcquireResult when done
    assist: bool = False        # ask the engine to offer staff help


@dataclass
class Step:
    id: str
    title: str
    instruction: str
    verify: Callable[[Observation], Verdict]
    hold_s: float = 1.5
    icon: str = "face"
    needs: tuple = ("face", "hand", "pose")   # models this step uses; the rest are skipped for speed
    acquire: Optional[Callable] = None        # optional: take a photo/reading once the hold is complete
    controller: Optional[Callable] = None     # optional: factory(attempt) -> guided controller (e.g. breathing)
    target: Optional[tuple] = None            # optional: (x, y) screen position of a target dot, fractions 0..1
    grace_s: float = 0.0                      # time at the start of the step before corrections are shown or spoken
    output: Optional[str] = None              # name of what this step produces (e.g. an image label); used in the saved record
    forgive_s: float = 0.0                    # brief lapses shorter than this do not restart the hold timer
    timeout_s: float = 0.0                    # after this long, fallback(obs) is used instead of waiting for a perfect result
    fallback: Optional[Callable] = None


_BIG = ("series", "waveform", "breaths")


def _light(data: dict) -> dict:
    """Event logs get the summary of a result, not its big arrays."""
    return {k: v for k, v in data.items() if k not in _BIG}


class Workflow:
    def __init__(self, exam_id: str, title: str, steps: list, cfg: Config = CONFIG,
                 clock: Callable[[], float] = time.monotonic,
                 on_event: Optional[Callable[[str, dict], None]] = None):
        self.exam_id, self.title, self.steps = exam_id, title, steps
        self.cfg, self.clock = cfg, clock
        self.on_event = on_event or (lambda kind, payload: None)
        self.status = "idle"      # idle | running | completed | stopped
        self._reset_step_vars()
        self.idx = 0
        self.speak, self.speak_id = "", 0
        self.state, self.message = State.NOT_STARTED, ""
        self.progress = 0.0
        self.assist_offered = False
        self.assist_requested = False
        self.assist_acknowledged = False
        self.results = []          # accepted captures, in order
        self.cooldown_until = 0.0
        self.rejected = 0          # rejected captures on the current step
        self.step_log = []         # one entry per finished or skipped step, for the saved record
        self.started_wall = self.ended_wall = None
        self.end_reason = None

    # ---- control -------------------------------------------------------------------------
    def start(self):
        self.idx = 0
        self.status = "running"
        self.assist_offered = self.assist_requested = self.assist_acknowledged = False
        self.results = []
        self.step_log = []
        self.started_wall, self.ended_wall, self.end_reason = time.time(), None, None
        self._begin_step()
        self.on_event("exam_started", {"exam": self.exam_id})

    def stop(self):
        if self.status == "running":
            self.status, self.end_reason, self.ended_wall = "stopped", "stopped", time.time()
            self.state, self.message = State.NOT_STARTED, "Examination stopped."
            self.on_event("exam_stopped", {"step": self.step.id if self.idx < len(self.steps) else None})

    def end_early(self, reason: str = "patient_ended"):
        """End now and keep what has been captured so far."""
        if self.status != "running":
            return
        self.status, self.end_reason, self.ended_wall = "ended", reason, time.time()
        self.progress = 1.0
        self.state, self.message = State.COMPLETED, "Your results so far have been saved."
        self._say("Your results so far have been saved. Thank you.")
        self.on_event("exam_ended_early", {"exam": self.exam_id, "at_step": self.step.id, "reason": reason})

    def skip_step(self):
        """Move on without this step (the record says it was skipped)."""
        if self.status != "running":
            return
        self.on_event("step_skipped", {"step": self.step.id})
        self._complete_step(status="skipped")

    def request_assist(self):
        """Patient pressed Call staff. The pipeline turns this event into the real notification."""
        self.assist_requested = True
        self.on_event("assist_requested", {
            "exam": self.exam_id, "exam_title": self.title,
            "step": self.step.id, "step_title": self.step.title,
            "state": self.state.value, "message": self.message,
            "rejected_captures": self.rejected, "reason": "patient_pressed_call_staff"})
        self._say("A member of staff has been called. Please wait.")

    def acknowledge_assist(self):
        """Staff pressed acknowledge on the staff screen."""
        self.assist_acknowledged = True
        self._say("A member of staff is coming to help you.")

    @property
    def needs(self) -> tuple:
        return self.step.needs if self.status == "running" else ()

    # ---- internals -----------------------------------------------------------------------
    @property
    def step(self) -> Step:
        return self.steps[self.idx]

    def _reset_step_vars(self):
        self.step_started = 0.0
        self.hold_started: Optional[float] = None
        self.last_msg = ""
        self.last_spoken_at = 0.0
        self.broken_holds = 0
        self.rejected = 0
        self.ctrl = None
        self.ctrl_attempt = 1
        self.bad_since = None

    def _begin_step(self):
        self._reset_step_vars()
        self.step_started = self.clock()
        self.state, self.message, self.progress = State.DETECTING, "", 0.0
        if self.step.controller:
            self.ctrl = self.step.controller(self.ctrl_attempt)
        self._say(self.step.instruction)
        self.on_event("step_started", {"step": self.step.id})

    def _say(self, text: str):
        self.speak, self.speak_id = text, self.speak_id + 1
        self.last_spoken_at = self.clock()

    def update(self, obs: Observation) -> dict:
        if self.status == "running":
            self._tick(obs)
        return self.snapshot()

    def _tick(self, obs: Observation):
        now = self.clock()
        if now < self.cooldown_until:      # a photo was just rejected: show the reason for a moment
            return
        ok, qmsg = quality.verdict(obs.quality, self.cfg)
        if self.ctrl is not None:
            self._tick_guided(obs, now, ok, qmsg)
            return
        st = self.step
        if st.timeout_s and st.fallback and now - self.step_started > st.timeout_s:
            res = st.fallback(obs)          # take the picture anyway, flagged as not confirmed
            if res.ok:
                self.results.append(dict(res.data, step=st.id, note="timeout_fallback"))
                self.on_event("capture_accepted", {"step": st.id, "note": "timeout_fallback", **_light(res.data)})
                self._complete_step(note="timeout_fallback")
                return
        v = st.verify(obs) if ok else Verdict(State.UNCERTAIN, qmsg)

        if v.state == State.CORRECT:
            self.bad_since = None
            if self.hold_started is None:
                self.hold_started = now
            held = now - self.hold_started
            self.progress = min(held / self.step.hold_s, 1.0)
            self.state, self.message = State.CORRECT, v.message
            if held >= self.step.hold_s:
                self._finish_step(obs, now)
            return

        # not correct: any running hold is broken, unless it is only a brief lapse (a blink, a jitter)
        if self.hold_started is not None and st.forgive_s > 0:
            self.bad_since = self.bad_since if self.bad_since is not None else now
            if now - self.bad_since <= st.forgive_s:
                return
        self.bad_since = None
        if self.hold_started is not None:
            self.broken_holds += 1
            self.hold_started = None
        self.progress = 0.0

        if (now - self.step_started < self.cfg.settle_s and v.state == State.NOT_STARTED) or \
                now - self.step_started < self.step.grace_s:
            self.state, self.message = State.DETECTING, ""
        else:
            self.state, self.message = v.state, v.message

        # speak corrections: when the message changes, or repeat if it persists
        if self.message and (self.message != self.last_msg or
                             now - self.last_spoken_at > self.cfg.reprompt_s):
            self._say(self.message)
            self.last_msg = self.message

        if not self.assist_offered and now - self.step_started > self.cfg.assist_after_s:
            self.assist_offered = True
            self.on_event("assist_offered", {"step": self.step.id})
            self._say("If you need help, press Call staff.")

    def _tick_guided(self, obs: Observation, now: float, ok: bool, qmsg: str):
        up = self.ctrl.update(obs, now, ok, qmsg)
        self.state, self.message, self.progress = up.state, up.message, up.progress
        if up.speak:
            self._say(up.speak)
        if up.assist and not self.assist_offered:
            self.assist_offered = True
            self.on_event("assist_offered", {"step": self.step.id, "reason": "guided_step_paused_long"})
        if not up.done:
            return
        res = up.result
        if res.ok:
            self.results.append(dict(res.data, step=self.step.id))
            self.on_event("capture_accepted", {"step": self.step.id, **_light(res.data)})
            self._complete_step()
            return
        self.rejected += 1
        self.ctrl_attempt += 1
        self.ctrl = self.step.controller(self.ctrl_attempt)
        self.state, self.message, self.progress = State.UNCERTAIN, res.message, 0.0
        self.cooldown_until = now + 3.0
        self.on_event("capture_rejected", {"step": self.step.id, "reason": res.message, **res.data})
        self._say(res.message)

    def _finish_step(self, obs: Observation, now: float):
        if self.step.acquire is None:
            self._complete_step()
            return
        res = self.step.acquire(obs)
        if res.ok:
            self.results.append(dict(res.data, step=self.step.id))
            self.on_event("capture_accepted", {"step": self.step.id, **_light(res.data)})
            self._complete_step()
            return
        # photo rejected: say why, wait a moment, try again
        self.rejected += 1
        self.hold_started, self.progress = None, 0.0
        self.state, self.message = State.UNCERTAIN, res.message
        self.last_msg = res.message
        self.cooldown_until = now + 2.5
        self.on_event("capture_rejected", {"step": self.step.id, "reason": res.message, **res.data})
        self._say(res.message)
        if self.rejected >= self.cfg.max_capture_attempts and not self.assist_offered:
            self.assist_offered = True
            self.on_event("assist_offered", {"step": self.step.id, "after_rejected_captures": self.rejected})

    def _complete_step(self, status: str = "completed", note: str = None):
        self.step_log.append({"id": self.step.id, "title": self.step.title, "output": self.step.output,
                              "status": status, "note": note, "rejected_captures": self.rejected,
                              "broken_holds": self.broken_holds,
                              "seconds": round(self.clock() - self.step_started, 1)})
        if status == "completed":
            self.on_event("step_completed", {"step": self.step.id, "broken_holds": self.broken_holds, "note": note})
        self.idx += 1
        self.assist_offered = False
        if self.idx >= len(self.steps):
            self.idx = len(self.steps) - 1
            self.status, self.ended_wall, self.end_reason = "completed", time.time(), "completed"
            self.state, self.message, self.progress = State.COMPLETED, "All steps are complete.", 1.0
            self._say("All steps are complete. Thank you.")
            self.on_event("exam_completed", {"exam": self.exam_id})
        else:
            self._begin_step()

    def _target(self):
        if self.status != "running":
            return None
        if self.ctrl is not None:
            return self.ctrl.ui().get("target")
        return list(self.step.target) if self.step.target else None

    def snapshot(self) -> dict:
        done_upto = len(self.steps) if self.status == "completed" else self.idx
        logged = {e["id"]: e["status"] for e in self.step_log}
        finished = self.status in ("completed", "ended")
        return {
            "exam": self.exam_id,
            "title": self.title,
            "status": self.status,
            "state": self.state.value,
            "message": self.message,
            "progress": round(self.progress, 3),
            "step_index": self.idx,
            "steps": [{"id": s.id, "title": s.title, "done": logged.get(s.id) == "completed" or (i < done_upto and s.id not in logged),
                       "skipped": logged.get(s.id) == "skipped"}
                      for i, s in enumerate(self.steps)],
            "step": {"id": self.step.id, "title": self.step.title,
                     "instruction": self.step.instruction, "icon": self.step.icon},
            "speak": self.speak,
            "speak_id": self.speak_id,
            "assist_offered": self.assist_offered,
            "assist_requested": self.assist_requested,
            "assist_acknowledged": self.assist_acknowledged,
            "results": [{"label": r["label"], "attempt": r["attempt"], "url": r.get("url"),
                         "quality": r.get("quality", {}), "summary": r.get("summary"), "verified": r.get("verified"),
                         "quality_ok": r.get("quality_ok"), "note": r.get("note"),
                         "data": {k: v for k, v in r.items() if k != "waveform"} if finished else None}
                        for r in self.results if not r.get("hidden")],
            "guide": self.ctrl.ui() if (self.ctrl is not None and self.status == "running") else None,
            "target": self._target(),
            "step_count": len(self.steps),
            "skip_available": self.status == "running" and self.idx < len(self.steps)
                              and self.clock() - self.step_started > self.cfg.skip_after_s,
        }
