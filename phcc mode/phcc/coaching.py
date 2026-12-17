"""Turns a short history of face positions into 'moving away / getting closer / lost / moving' signals."""
from collections import deque

from .config import CONFIG
from .observation import Observation

NOSE, LEFT_CHEEK, RIGHT_CHEEK = 1, 234, 454


class FaceTracker:
    def __init__(self, cfg=CONFIG):
        self.cfg = cfg
        self.hist = deque()       # (t, width, nose_x, nose_y)
        self.last_seen = None

    def reset(self):
        self.hist.clear()
        self.last_seen = None

    def update(self, obs: Observation) -> None:
        now = obs.timestamp
        if obs.face is None:
            obs.face_lost_recently = self.last_seen is not None and (now - self.last_seen) < self.cfg.lost_s
            if self.last_seen is not None and now - self.last_seen > 0.7:
                self.hist.clear()
            return

        f = obs.face
        width = abs(f[RIGHT_CHEEK][0] - f[LEFT_CHEEK][0])
        self.hist.append((now, width, f[NOSE][0], f[NOSE][1]))
        while self.hist and now - self.hist[0][0] > self.cfg.trend_window_s:
            self.hist.popleft()
        self.last_seen = now
        obs.face_width = width

        n = len(self.hist)
        if n >= 6:
            k = max(n // 3, 2)
            old = sum(h[1] for h in list(self.hist)[:k]) / k
            new = sum(h[1] for h in list(self.hist)[-k:]) / k
            ratio = new / max(old, 1e-6)
            if ratio < self.cfg.trend_away_ratio:
                obs.distance_trend = "away"
            elif ratio > self.cfg.trend_closer_ratio:
                obs.distance_trend = "closer"

        recent = [h for h in self.hist if now - h[0] <= 0.6]
        if len(recent) >= 3:
            dx = max(h[2] for h in recent) - min(h[2] for h in recent)
            dy = max(h[3] for h in recent) - min(h[3] for h in recent)
            obs.motion = max(dx, dy) / max(width, 1e-6)


class BodyTracker:
    """Same idea as FaceTracker but for the shoulders: distance trend, lost-from-view and sitting still."""
    def __init__(self, cfg=CONFIG):
        self.cfg = cfg
        self.hist = deque()       # (t, shoulder_width, nose_x, nose_y)
        self.last_seen = None

    def reset(self):
        self.hist.clear()
        self.last_seen = None

    def update(self, obs: Observation) -> None:
        now, p = obs.timestamp, obs.pose
        if p is None or p[11][3] < 0.5 or p[12][3] < 0.5:
            obs.pose_lost_recently = self.last_seen is not None and (now - self.last_seen) < self.cfg.lost_s
            if self.last_seen is not None and now - self.last_seen > 0.7:
                self.hist.clear()
            return
        sw = abs(p[11][0] - p[12][0])
        self.hist.append((now, sw, p[0][0], p[0][1]))
        while self.hist and now - self.hist[0][0] > self.cfg.trend_window_s:
            self.hist.popleft()
        self.last_seen = now
        obs.shoulder_width = sw
        n = len(self.hist)
        if n >= 6:
            k = max(n // 3, 2)
            old = sum(h[1] for h in list(self.hist)[:k]) / k
            new = sum(h[1] for h in list(self.hist)[-k:]) / k
            ratio = new / max(old, 1e-6)
            obs.body_trend = "away" if ratio < self.cfg.trend_away_ratio else "closer" if ratio > self.cfg.trend_closer_ratio else "steady"
        recent = [h for h in self.hist if now - h[0] <= 1.0]
        if len(recent) >= 3:
            dx = max(h[2] for h in recent) - min(h[2] for h in recent)
            dy = max(h[3] for h in recent) - min(h[3] for h in recent)
            obs.body_motion = max(dx, dy) / max(sw, 1e-6)
