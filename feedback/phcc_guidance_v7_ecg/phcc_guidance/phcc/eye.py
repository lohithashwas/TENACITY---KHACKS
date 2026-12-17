"""Eye examination support: iris-based gaze estimate, calibration against on-screen dots, eye crops.

HONEST LIMITS: this estimates where the patient is looking on the screen from the iris position seen by an
ordinary camera, calibrated per patient. It is accurate enough to tell "looking at the target / looking
left / looking up" and to confirm the eyes are steady, not to measure gaze angles in degrees. Detailed eye
images need suitable optics; a laptop webcam only gives a coarse picture of the eyes.
"""
import math
from collections import deque

import numpy as np

from .acquisition import AcquireResult
from .config import CONFIG
from .observation import Observation
from .workflow import GuideUpdate, State

# face-mesh indices (478-point model with iris)
R_OUT, R_IN, R_UP, R_LO, R_IRIS = 33, 133, 159, 145, 468       # patient's right eye (image left)
L_IN, L_OUT, L_UP, L_LO, L_IRIS = 362, 263, 386, 374, 473      # patient's left eye (image right)
R_BROW, L_BROW, NOSE, CHEEK_L, CHEEK_R, CHIN = 105, 334, 1, 234, 454, 152


def _eye(face, W, H, iris, a, b, up, lo):
    px = lambda i: np.array([face[i][0] * W, face[i][1] * H])
    A, B, I, U, L = px(a), px(b), px(iris), px(up), px(lo)
    axis = B - A
    width = float(np.linalg.norm(axis))
    if width < 1e-3:
        return 0.5, 0.5, 0.0
    rx = float(np.dot(I - A, axis) / width ** 2)                   # 0 = first corner, 1 = second corner
    gap = L[1] - U[1]
    ry = float((I[1] - U[1]) / gap) if gap > 1e-3 else 0.5         # 0 = upper lid, 1 = lower lid
    return rx, ry, float(gap / width)


def compute_features(obs: Observation) -> None:
    """Fill obs.eye_feat, obs.eye_open, obs.head_yaw from the face landmarks."""
    f = obs.face
    if f is None or len(f) < 478 or obs.width == 0:
        obs.eye_feat = None
        return
    W, H = obs.width, obs.height
    rx1, ry1, open1 = _eye(f, W, H, R_IRIS, R_OUT, R_IN, R_UP, R_LO)
    rx2, ry2, open2 = _eye(f, W, H, L_IRIS, L_IN, L_OUT, L_UP, L_LO)
    yaw = (f[NOSE][0] - f[CHEEK_L][0]) / max(f[CHEEK_R][0] - f[CHEEK_L][0], 1e-6)
    eye_mid_y = (f[R_OUT][1] + f[L_OUT][1] + f[R_IN][1] + f[L_IN][1]) / 4
    pitch = (f[NOSE][1] - eye_mid_y) / max(f[CHIN][1] - eye_mid_y, 1e-6)
    obs.eye_feat = np.array([(rx1 + rx2) / 2, (ry1 + ry2) / 2, yaw, pitch])
    obs.eye_open = float(min(open1, open2))
    obs.head_yaw = float(yaw)


def eye_box(face, W, H, which="both"):
    """Pixel box around both eyes, or around the patient's 'left' / 'right' eye."""
    ids = {"both": [R_OUT, R_IN, L_IN, L_OUT, R_UP, R_LO, L_UP, L_LO, R_BROW, L_BROW],
           "right": [R_OUT, R_IN, R_UP, R_LO, R_BROW],
           "left": [L_IN, L_OUT, L_UP, L_LO, L_BROW]}[which]
    p = face[ids, :2] * [W, H]
    x0, y0 = p.min(axis=0)
    x1, y1 = p.max(axis=0)
    bw, bh = x1 - x0, y1 - y0
    x0, x1 = x0 - 0.35 * bw, x1 + 0.35 * bw
    y0, y1 = y0 - 0.5 * bh, y1 + 0.5 * bh
    return (int(max(x0, 0)), int(max(y0, 0)), int(min(x1, W)), int(min(y1, H)))


class GazeEstimator:
    """Maps eye features to a screen position with a ridge regression fitted during calibration."""

    def __init__(self):
        self.mu = self.sd = self.w = None
        self.usable = False
        self.error = None

    def fit(self, feats: np.ndarray, targets: np.ndarray, ridge: float = 1e-2) -> None:
        self.mu, self.sd = feats.mean(axis=0), feats.std(axis=0) + 1e-6
        X = np.hstack([(feats - self.mu) / self.sd, np.ones((len(feats), 1))])
        reg = ridge * np.eye(X.shape[1])
        reg[-1, -1] = 0.0                                        # do not shrink the bias term
        self.w = np.linalg.solve(X.T @ X + reg, X.T @ targets)

    def predict(self, feat: np.ndarray):
        x = np.append((feat - self.mu) / self.sd, 1.0)
        return tuple(np.clip(x @ self.w, -0.3, 1.3))


class GazeTracker:
    """Per-frame: predict gaze, smooth it, measure how steady it is."""

    def __init__(self, cfg=CONFIG):
        self.cfg, self.hist, self.sm = cfg, deque(), None

    def reset(self):
        self.hist.clear()
        self.sm = None

    def update(self, obs: Observation, est: GazeEstimator) -> None:
        if obs.eye_feat is None or est is None or not est.usable:
            self.reset()
            return
        if obs.eye_open < self.cfg.eye_open_min:      # blink: ignore this sample
            return
        p = np.array(est.predict(obs.eye_feat))
        self.sm = p if self.sm is None else 0.65 * self.sm + 0.35 * p
        obs.gaze = (float(self.sm[0]), float(self.sm[1]))
        self.hist.append((obs.timestamp, *obs.gaze))
        while self.hist and obs.timestamp - self.hist[0][0] > 0.8:
            self.hist.popleft()
        if len(self.hist) >= 4:
            a = np.array([[h[1], h[2]] for h in self.hist])
            obs.gaze_disp = float(math.sqrt(a[:, 0].var() + a[:, 1].var()))


class EyeCalibration:
    """Shows dots at known screen positions and learns how this patient's eye features map to the screen."""

    def __init__(self, cfg, attempt, ctx):
        self.cfg, self.attempt, self.ctx = cfg, attempt, ctx
        self.points = list(cfg.eye_calib_points)
        self.samples = [[] for _ in self.points]
        self.idx = 0
        self.point_start = None
        self.last_now = None
        self.last_speak = -99.0
        self.paused_s = 0.0

    def update(self, obs, now, quality_ok, qmsg) -> GuideUpdate:
        from .exams.common import face_framing
        cfg = self.cfg
        if self.point_start is None:
            self.point_start = self.last_now = now
        dt, self.last_now = max(now - self.last_now, 0.0), now
        progress = self.idx / len(self.points)

        reason, state = None, State.UNCERTAIN
        if not quality_ok:
            reason = qmsg
        else:
            problem = face_framing(obs, cfg.eye_face_min_width, cfg.eye_face_max_width,
                                   yaw=cfg.eye_yaw_range, cx=(0.25, 0.75), cy=(0.2, 0.8))
            if problem:
                reason, state = problem.message, problem.state
        if reason:
            self.point_start += dt                              # the clock stops while the patient is not ready
            self.paused_s += dt
            speak = reason if now - self.last_speak > 7 else ""
            if speak:
                self.last_speak = now
            return GuideUpdate(state, reason, progress, speak, assist=self.paused_s > 15)

        el = now - self.point_start
        if el >= cfg.eye_calib_settle_s and obs.eye_feat is not None and obs.eye_open >= cfg.eye_open_min:
            self.samples[self.idx].append(obs.eye_feat.copy())
        if el >= cfg.eye_calib_settle_s + cfg.eye_calib_collect_s:
            self.idx += 1
            self.point_start = now
            if self.idx >= len(self.points):
                return self._finish()
        return GuideUpdate(State.CORRECT, "Keep looking at the dot.", self.idx / len(self.points))

    def _finish(self) -> GuideUpdate:
        cfg = self.cfg
        keep = [i for i, s in enumerate(self.samples) if len(s) >= 5]
        feats = np.vstack([np.array(self.samples[i]) for i in keep]) if keep else np.zeros((0, 4))
        targs = np.vstack([np.tile(self.points[i], (len(self.samples[i]), 1)) for i in keep]) if keep else np.zeros((0, 2))
        err, good = None, False
        if len(keep) >= 7:
            est = GazeEstimator()
            est.fit(feats, targs)
            errs = [math.dist(np.median([est.predict(f) for f in self.samples[i]], axis=0), self.points[i]) for i in keep]
            err = float(np.mean(errs))
            good = err <= cfg.eye_calib_max_error
            if good:
                est.error, est.usable = err, True
                self.ctx.gaze = est
        if not good:
            self.ctx.gaze.usable = False
        last = self.attempt >= cfg.eye_calib_max_attempts
        ok = good or last
        summary = (f"Gaze calibrated: mean error {err:.2f} of the screen." if good else
                   "Gaze could not be calibrated well. Photos were taken without gaze confirmation.")
        data = {"label": "eye_calibration", "attempt": self.attempt, "hidden": True, "verified": good,
                "summary": summary, "mean_error": None if err is None else round(err, 3), "points_used": len(keep),
                "points_total": len(self.points)}
        if self.ctx.capturer is not None:
            data["record"] = self.ctx.capturer.save_json(f"eye_calibration_try{self.attempt}.json", {
                **data, "points": [{"target": list(self.points[i]), "n": len(self.samples[i]),
                                    "median_features": [round(float(x), 4) for x in np.median(self.samples[i], axis=0)]}
                                   for i in range(len(self.points)) if self.samples[i]]})
        msg = "" if ok else "I could not follow your eyes well. Let's try the dots again."
        return GuideUpdate(State.COMPLETED if ok else State.UNCERTAIN, msg, 1.0, msg, done=True,
                           result=AcquireResult(ok, msg, data))

    def ui(self) -> dict:
        i = min(self.idx, len(self.points) - 1)
        return {"active": True, "kind": "eye_calibration", "target": list(self.points[i]),
                "point": i + 1, "points": len(self.points)}
