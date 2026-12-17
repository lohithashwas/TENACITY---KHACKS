"""ECG electrode placement support: find coloured electrodes, check chest/limb sites, and log acquisition triggers."""
from datetime import datetime
import json
import math
import threading
import time

import cv2
import numpy as np

from .config import CONFIG

L_SH, R_SH, NOSE = 11, 12, 0
COLOUR_BGR = {"red": (60, 60, 230), "yellow": (40, 220, 240), "green": (80, 200, 80), "blue": (230, 120, 40),
              "white": (240, 240, 240), "black": (60, 60, 60)}

_TRIGGER_LOCK = threading.Lock()
_TRIGGER_HANDLERS = []


def register_trigger_handler(fn):
    """Register fn(trigger_record: dict) called whenever ECG data acquisition starts or completes."""
    _TRIGGER_HANDLERS.append(fn)


def fire_trigger(cfg, info: dict) -> dict:
    """Persist an ECG acquisition trigger record in the backend (JSONL file + registered handlers)."""
    now = time.time()
    rec = {
        "ts": now,
        "triggered_at": datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds"),
        **info,
    }
    with _TRIGGER_LOCK:
        try:
            cfg.ecg_trigger_log.parent.mkdir(parents=True, exist_ok=True)
            with open(cfg.ecg_trigger_log, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, default=str) + "\n")
        except OSError as e:
            print(f"[ECG TRIGGER] could not write log: {e}")
    print(f"[ECG TRIGGER] {rec.get('event')} session={rec.get('session')} mode={rec.get('mode')}")
    for fn in list(_TRIGGER_HANDLERS):
        try:
            fn(rec)
        except Exception as e:
            print(f"[ECG TRIGGER] handler error: {e}")
    return rec


def read_triggers(cfg=CONFIG, limit: int = 50) -> list[dict]:
    """Read recent backend ECG acquisition triggers."""
    if not cfg.ecg_trigger_log.exists():
        return []
    lines = [ln for ln in cfg.ecg_trigger_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [json.loads(ln) for ln in lines[-limit:]]


def detect_electrodes(frame_bgr, specs, min_area=CONFIG.ecg_min_area_px, ignore_circle=None):
    """Find the biggest blob of each electrode colour. Returns {name: {"x","y","area"}} in pixels.

    ignore_circle=(x, y, r) blanks out an area (the head: lips are red too)."""
    blur = cv2.GaussianBlur(frame_bgr, (5, 5), 0)
    hsv = cv2.cvtColor(blur, cv2.COLOR_BGR2HSV)
    kernel = np.ones((3, 3), np.uint8)
    found = {}
    for spec in specs:
        mask = np.zeros(hsv.shape[:2], np.uint8)
        for lo, hi in spec["hsv"]:
            mask |= cv2.inRange(hsv, np.array(lo, np.uint8), np.array(hi, np.uint8))
        if ignore_circle is not None:
            cv2.circle(mask, (int(ignore_circle[0]), int(ignore_circle[1])), int(ignore_circle[2]), 0, -1)
        mask = cv2.morphologyEx(cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel), cv2.MORPH_CLOSE, kernel)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        c = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(c)
        if area < min_area:
            continue
        m = cv2.moments(c)
        found[spec["name"]] = {"x": m["m10"] / m["m00"], "y": m["m01"] / m["m00"], "area": float(area)}
    return found


def head_circle(obs):
    """Area to ignore when looking for electrodes (the face), from the pose landmarks."""
    p = obs.pose
    if p is None or p[NOSE][3] < 0.5:
        return None
    sw = abs(p[L_SH][0] - p[R_SH][0]) * obs.width
    if sw < 10:
        return None
    return (p[NOSE][0] * obs.width, p[NOSE][1] * obs.height, 0.38 * sw)


def _shoulder_width_px(obs) -> float:
    p = obs.pose
    if p is not None and p[L_SH][3] >= 0.5 and p[R_SH][3] >= 0.5:
        return float(abs(p[L_SH][0] - p[R_SH][0]) * obs.width)
    return 0.0


def site_circle(obs, spec):
    """Where this electrode should go: (x, y, radius) in analysis-frame pixels."""
    p, W, H = obs.pose, obs.width, obs.height
    a = spec["anchor"]
    ax, ay = float(p[a][0] * W), float(p[a][1] * H)
    sw = _shoulder_width_px(obs)
    if "anchor_b" in spec:
        b = spec["anchor_b"]
        if p[b][3] >= 0.5:
            lerp = spec.get("lerp", 0.2)
            ax = (1.0 - lerp) * ax + lerp * float(p[b][0] * W)
            ay = (1.0 - lerp) * ay + lerp * float(p[b][1] * H)
        r = max(spec["radius"] * sw, 0.09 * W) if sw >= 20 else 0.13 * W
        return (ax + spec.get("dx", 0.0) * W, ay + spec.get("dy", 0.0) * H, r)
    return (ax + spec["dx"] * sw, ay + spec["dy"] * sw, spec["radius"] * sw)


def limb_visible(obs, spec) -> tuple[bool, str]:
    """True when the target limb landmark for a limb electrode is clearly inside the frame."""
    p = obs.pose
    a = spec["anchor"]
    if p is None or p[a][3] < 0.5 or not (0.02 <= p[a][0] <= 0.98 and 0.02 <= p[a][1] <= 0.98):
        return False, spec.get("missing_text", f"I cannot see {spec['site_text']}. Please show it to the camera.")
    return True, ""


def held_by_hand(obs, x, y):
    """True if the point lies inside (a slightly grown) box around one of the visible hands."""
    for h in obs.hands:
        pts = h[:, :2] * [obs.width, obs.height]
        x0, y0 = pts.min(axis=0)
        x1, y1 = pts.max(axis=0)
        m = 0.2 * max(x1 - x0, y1 - y0)
        if x0 - m <= x <= x1 + m and y0 - m <= y <= y1 + m:
            return True
    return False


def move_hint(obs, spec, x, y, circle):
    """Plain words for how to move the electrode, in the patient's own terms (not left/right of the screen)."""
    cx, cy, _ = circle
    if "anchor_b" in spec:
        dx, dy = x - cx, y - cy
        if abs(dx) >= abs(dy):
            return "a little to your right" if dx > 0 else "a little to your left"
        return "a little lower" if dy < 0 else "a little higher"
    mid_x = (obs.pose[L_SH][0] + obs.pose[R_SH][0]) / 2 * obs.width
    outward = 1.0 if cx > mid_x else -1.0                        # which way is 'toward the side of the body' on the picture
    dx, dy = (x - cx) * outward, y - cy
    if abs(dx) >= abs(dy):
        return "toward the middle of your chest" if dx > 0 else "toward the side of your body"
    return "a little lower" if dy < 0 else "a little higher"


def site_box_full(obs, spec, frame_w: int, frame_h: int):
    """Pixel box (in the full-resolution frame) around a single limb electrode site for documentation photos."""
    cx, cy, cr = site_circle(obs, spec)
    kx, ky = frame_w / max(obs.width, 1), frame_h / max(obs.height, 1)
    cx_f, cy_f, r_f = cx * kx, cy * ky, cr * kx * 1.6
    return (int(max(cx_f - r_f, 0)), int(max(cy_f - r_f, 0)),
            int(min(cx_f + r_f, frame_w)), int(min(cy_f + r_f, frame_h)))


def torso_box(obs, frame_w, frame_h):
    """Pixel box (in the full-resolution frame) covering shoulders to lower chest, for the placement photo."""
    p = obs.pose
    sw = abs(p[L_SH][0] - p[R_SH][0])
    x0 = min(p[L_SH][0], p[R_SH][0]) - 0.4 * sw
    x1 = max(p[L_SH][0], p[R_SH][0]) + 0.4 * sw
    y0 = min(p[L_SH][1], p[R_SH][1]) - 0.5 * sw * obs.width / obs.height
    y1 = (p[L_SH][1] + p[R_SH][1]) / 2 + 2.0 * sw * obs.width / obs.height
    return (int(max(x0, 0) * frame_w), int(max(y0, 0) * frame_h), int(min(x1, 1) * frame_w), int(min(y1, 1) * frame_h))
