"""Guided breathing with a camera-based breath counter.

IMPORTANT: the camera count is an estimate of *visible* breathing movement. It is not a clinically
validated respiratory rate and must never be presented as one. Cycle definition, pace and count are
proposals that the clinical team must approve (see Config.breath_*).
"""
import math
from collections import deque

import cv2
import numpy as np

from .acquisition import AcquireResult
from .config import CONFIG
from .workflow import GuideUpdate, State

L_SH, R_SH, NOSE = 11, 12, 0
FLOW_W = 160          # frames are shrunk to this width for the motion analysis


def _alpha(dt: float, tau: float) -> float:
    return 1.0 - math.exp(-max(dt, 1e-3) / tau)


class ChestSignal:
    """Measures up/down movement of the upper chest and shoulders, relative to the head, from video."""

    def __init__(self, cfg=CONFIG):
        self.cfg = cfg
        self.prev = None
        self.y = 0.0
        self.base = None
        self.lp = 0.0
        self.last_t = None

    def update(self, obs, now):
        """Return (filtered value or None, rois). Positive values mean the chest moved up (breathing in)."""
        p, frame = obs.pose, obs.frame
        if p is None or frame is None or p[L_SH][3] < 0.5 or p[R_SH][3] < 0.5:
            self.prev = None
            return None, {}
        h, w = frame.shape[:2]
        fw, fh = FLOW_W, max(int(h * FLOW_W / w), 8)
        g = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (fw, fh), interpolation=cv2.INTER_AREA)

        sw = abs(p[L_SH][0] - p[R_SH][0]) * fw
        mx = (p[L_SH][0] + p[R_SH][0]) / 2 * fw
        my = (p[L_SH][1] + p[R_SH][1]) / 2 * fh
        nx, ny = p[NOSE][0] * fw, p[NOSE][1] * fh
        clamp = lambda x0, y0, x1, y1: (int(max(x0, 0)), int(max(y0, 0)), int(min(x1, fw)), int(min(y1, fh)))
        chest = clamp(mx - 0.35 * sw, my - 0.10 * sw, mx + 0.35 * sw, my + 0.45 * sw)
        head = clamp(nx - 0.20 * sw, ny - 0.25 * sw, nx + 0.20 * sw, ny + 0.05 * sw)
        rois = {"chest": (chest[0] / fw, chest[1] / fh, chest[2] / fw, chest[3] / fh),
                "head": (head[0] / fw, head[1] / fh, head[2] / fw, head[3] / fh)}
        if chest[2] - chest[0] < 6 or chest[3] - chest[1] < 6:
            self.prev = None
            return None, rois

        if self.prev is None or self.prev.shape != g.shape:
            self.prev, self.last_t = g, now
            return None, rois
        flow = cv2.calcOpticalFlowFarneback(self.prev, g, None, 0.5, 2, 15, 2, 5, 1.1, 0)
        self.prev = g
        dy_chest = float(flow[chest[1]:chest[3], chest[0]:chest[2], 1].mean())
        dy_head = 0.0
        if head[2] - head[0] >= 4 and head[3] - head[1] >= 4:
            dy_head = float(flow[head[1]:head[3], head[0]:head[2], 1].mean())
        self.y += -(dy_chest - self.cfg.breath_ref_weight * dy_head)

        dt = now - self.last_t if self.last_t is not None else 0.1
        self.last_t = now
        if self.base is None:
            self.base = self.y
        self.base += _alpha(dt, 5.0) * (self.y - self.base)         # slow baseline (removes drift)
        hp = self.y - self.base
        self.lp += _alpha(dt, 0.4) * (hp - self.lp)                 # smoothing
        return self.lp, rois


class CycleCounter:
    """Counts breaths in a detrended signal: one breath = a rise through the upper threshold after a dip below the lower one."""

    def __init__(self, min_gap_s=1.5, win_s=12.0, rel=0.25, min_amp=0.5):
        self.min_gap_s, self.win_s, self.rel, self.min_amp = min_gap_s, win_s, rel, min_amp
        self.buf = deque()
        self.state = "low"
        self.count = 0
        self.stamps = []
        self.last_t = -1e9
        self.p2p = 0.0
        self.valid = False

    def update(self, t, v):
        self.buf.append((t, v))
        while self.buf and t - self.buf[0][0] > self.win_s:
            self.buf.popleft()
        if len(self.buf) < 10:
            return
        vals = np.array([x for _, x in self.buf])
        lo, hi = np.percentile(vals, 10), np.percentile(vals, 90)
        self.p2p = float(hi - lo)
        self.valid = self.p2p >= self.min_amp
        if not self.valid:
            return
        mid, h = (hi + lo) / 2, self.rel * self.p2p
        if v < mid - h:
            self.state = "low"
        elif v > mid + h and self.state == "low" and t - self.last_t >= self.min_gap_s:
            self.count += 1
            self.stamps.append(round(t, 2))
            self.last_t = t
            self.state = "high"


class BreathingGuide:
    """Timed controller for the breathing step: countdown, paced in/out cycles, pauses when the patient is not ready."""

    def __init__(self, cfg, attempt, capturer, sit_check):
        self.cfg, self.attempt, self.capturer, self.sit_check = cfg, attempt, capturer, sit_check
        self.signal = ChestSignal(cfg)
        self.counter = CycleCounter(min_amp=cfg.breath_min_amp)
        self.started = None
        self.last_now = None
        self.now = 0.0
        self.phase = "prep"
        self.active = 0.0
        self.paused = False
        self.pause_start = None
        self.paused_total = 0.0
        self.bad_since = None
        self.good_since = None
        self.last_key = None
        self.last_pause_say = 0.0
        self.last_reason = ""
        self.trace = deque(maxlen=150)
        self.live = 0.5                 # 0..1 live chest level for the second circle
        self.series_t, self.series_v = [], []
        self.last_series = -1.0

    # ---- engine interface ----------------------------------------------------------------
    def update(self, obs, now, quality_ok, qmsg) -> GuideUpdate:
        cfg = self.cfg
        if self.started is None:
            self.started = self.last_now = now
        dt = max(now - self.last_now, 0.0)
        self.last_now = self.now = now

        v, rois = self.signal.update(obs, now)
        obs.rois = rois
        if v is not None:
            self.trace.append(v)
            if len(self.trace) >= 10:
                vals = np.array(self.trace)
                lo, hi = np.percentile(vals, 5), np.percentile(vals, 95)
                span = max(hi - lo, 2 * cfg.breath_min_amp) * 1.1
                self.live = float(min(max(0.5 + (v - (hi + lo) / 2) / span, 0.0), 1.0))

        # is the patient ready? (quality, posture, sitting still)
        reason, rstate = None, State.UNCERTAIN
        verdict = self.sit_check(obs)
        if not quality_ok:
            reason = qmsg
        elif verdict.state != State.CORRECT:
            reason, rstate = verdict.message, verdict.state
        elif obs.body_motion > cfg.body_max_motion:
            reason, rstate = "Please sit still.", State.INCORRECT
        if reason:
            self.last_reason = reason

        if self.phase == "prep":
            if reason:
                self.started = now            # restart the countdown until the patient is settled
                return GuideUpdate(rstate, reason, 0.0, speak=reason if now - self.last_pause_say > 8 else "")
            if now - self.started >= cfg.breath_prep_s:
                self.phase, self.active = "run", 0.0
                return GuideUpdate(State.CORRECT, "Breathe with the circle.", 0.0, speak="Breathe in slowly.")
            return GuideUpdate(State.DETECTING, "Get ready. We will start in a moment.", 0.0)

        speak = ""
        if reason:
            self.good_since = None
            self.bad_since = self.bad_since if self.bad_since is not None else now
            if not self.paused and now - self.bad_since >= cfg.breath_pause_after_s:
                self.paused, self.pause_start, self.last_pause_say = True, now, now
                speak = f"Let's pause. {reason}"
            elif self.paused and now - self.last_pause_say > 8:
                self.last_pause_say = now
                speak = reason
        else:
            self.bad_since = None
            if self.paused:
                self.good_since = self.good_since if self.good_since is not None else now
                if now - self.good_since >= 1.0:
                    self.paused = False
                    self.paused_total += now - self.pause_start
                    speak = "Good. Let's continue."

        if not self.paused:
            self.active += dt
            if v is not None:
                self.counter.update(self.active, v)          # active time: pauses are excluded
                if self.active - self.last_series >= 0.2:
                    self.last_series = self.active
                    self.series_t.append(round(self.active, 2))
                    self.series_v.append(round(v, 2))

        n = cfg.breath_cycles
        cyc_len = cfg.breath_in_s + cfg.breath_out_s
        cycle = int(self.active // cyc_len)
        if cycle >= n:
            return self._finish()
        within = self.active - cycle * cyc_len
        self.phase_name = "in" if within < cfg.breath_in_s else "out"

        key = (cycle, self.phase_name)
        if key != self.last_key and not self.paused:
            self.last_key = key
            if not speak:
                if self.phase_name == "in":
                    prefix = ""
                    if n >= 5 and cycle > 0 and cycle == n // 2:
                        prefix = f"You have completed {cycle} cycles. Please continue. "
                    elif cycle == n - 1:
                        prefix = "Last breath. "
                    speak = prefix + "Breathe in slowly."
                else:
                    speak = "Now breathe out slowly."

        progress = min(self.active / (n * cyc_len), 1.0)
        if self.paused:
            state, msg = rstate if reason else State.UNCERTAIN, reason or self.last_reason
            assist = now - self.pause_start > 20
            return GuideUpdate(state, msg, progress, speak, assist=assist)
        if self.active > 15 and not self.counter.valid:
            return GuideUpdate(State.UNCERTAIN, "I cannot see your breathing clearly. Please sit still and face the camera.",
                               progress, speak)
        return GuideUpdate(State.CORRECT, "Breathe with the circle.", progress, speak)

    def _finish(self) -> GuideUpdate:
        cfg, n = self.cfg, self.cfg.breath_cycles
        observed = self.counter.count
        verified = self.counter.valid and abs(observed - n) <= cfg.breath_tolerance
        last_try = self.attempt >= cfg.breath_max_attempts
        ok = verified or last_try
        rate = None
        if len(self.counter.stamps) >= 3:
            gaps = np.diff(self.counter.stamps)
            rate = round(60.0 / float(np.mean(gaps)), 1)
        if verified:
            summary = f"{n} guided breaths; the camera counted {observed} (an estimate)."
        else:
            summary = (f"{n} guided breaths; the camera could not confirm the count "
                       f"(it counted {observed}). Not verified.")
        stamps = self.counter.stamps
        breaths = [{"n": i + 1, "t": t, "interval": round(t - stamps[i - 1], 2) if i else None}
                   for i, t in enumerate(stamps)]
        data = {"label": "breathing", "attempt": self.attempt, "verified": verified, "summary": summary,
                "breaths": breaths,
                "series": {"t": self.series_t, "v": self.series_v},
                "guide": {"in_s": cfg.breath_in_s, "out_s": cfg.breath_out_s, "cycles": n},
                "guided_cycles": n, "observed_cycles": observed, "observed_rate_per_min_estimate": rate,
                "signal_swing": round(self.counter.p2p, 2), "paused_s": round(self.paused_total, 1),
                "cycle_timestamps_s": stamps, "pace_in_s": cfg.breath_in_s, "pace_out_s": cfg.breath_out_s,
                "sensor": "pulse oximeter not connected in this version",
                "note": "camera count is an estimate of visible movement, not a validated respiratory rate"}
        if self.capturer is not None:
            data["record"] = self.capturer.save_json(f"breathing_try{self.attempt}.json",
                                                      data)
        msg = "" if ok else "I could not confirm your breathing. Let's try once more."
        speak = "Thank you. That is the end of the breathing exercise." if ok else msg
        return GuideUpdate(State.COMPLETED if ok else State.UNCERTAIN, msg, 1.0, speak, done=True,
                           result=AcquireResult(ok, msg, data))

    # ---- for the UI ------------------------------------------------------------------------
    def ui(self) -> dict:
        cfg = self.cfg
        if self.phase == "prep":
            return {"active": True, "kind": "breathing", "live": round(self.live, 3), "phase": "prep", "elapsed": round(max(self.now - (self.started or self.now), 0), 2),
                    "length": cfg.breath_prep_s, "cycle": 0, "cycles": cfg.breath_cycles, "paused": False}
        cyc_len = cfg.breath_in_s + cfg.breath_out_s
        cycle = min(int(self.active // cyc_len), cfg.breath_cycles - 1)
        within = self.active - cycle * cyc_len
        if within < cfg.breath_in_s:
            phase, elapsed, length = "in", within, cfg.breath_in_s
        else:
            phase, elapsed, length = "out", within - cfg.breath_in_s, cfg.breath_out_s
        return {"active": True, "kind": "breathing", "live": round(self.live, 3),
                "phase": phase, "elapsed": round(elapsed, 2), "length": length,
                "cycle": cycle + 1, "cycles": cfg.breath_cycles, "paused": self.paused}

    def dev(self) -> dict:
        return {"signal": [round(x, 2) for x in self.trace], "count": self.counter.count,
                "swing": round(self.counter.p2p, 2), "valid": self.counter.valid, "active_s": round(self.active, 1)}
