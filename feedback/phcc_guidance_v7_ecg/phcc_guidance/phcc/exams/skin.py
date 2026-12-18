"""Wound, Burn, and Allergy / Skin photo acquisition with automatic body-part identification and 3-2-1 countdown.

Guides the patient to show the affected area inside the center target ring on camera, identifies the
closest visible body part from MediaPipe pose/hand landmarks (e.g. left/right hand, forearm, face,
shoulder, chest, leg), counts down 3-2-1 with spoken cues, and saves the crop under:
  - wound   -> images/wound.jpg  (Supabase input_label: 'wound')
  - burn    -> images/burn.jpg   (Supabase input_label: 'burn')
  - allergy -> images/skin.jpg   (Supabase input_label: 'skin')
"""
import math

from ..acquisition import AcquireResult
from ..config import CONFIG
from ..observation import Observation
from ..workflow import GuideUpdate, State, Step, Verdict

# MediaPipe pose landmark names for body-part identification
_POSE_PARTS = (
    (0, "face or head"),
    (11, "left shoulder"),
    (12, "right shoulder"),
    (13, "left upper arm"),
    (14, "right upper arm"),
    (15, "left wrist or forearm"),
    (16, "right wrist or forearm"),
    (23, "left hip or torso"),
    (24, "right hip or torso"),
    (25, "left knee or leg"),
    (26, "right knee or leg"),
    (27, "left ankle or foot"),
    (28, "right ankle or foot"),
)


def identify_body_part(obs: Observation) -> tuple[str, tuple[float, float]]:
    """Identify which body part is closest to the center target (0.5, 0.5). Returns (name, (nx, ny))."""
    cx, cy = 0.5, 0.5
    best_name, best_pt, best_d = "affected area", (cx, cy), 999.0

    for hand in (obs.hands or []):
        hx = float(hand[:, 0].mean())
        hy = float(hand[:, 1].mean())
        d = math.hypot(hx - cx, hy - cy)
        if d < 0.35 and d < best_d:
            side = "right" if hx < 0.5 else "left"
            best_name, best_pt, best_d = f"{side} hand", (hx, hy), d

    p = obs.pose
    if p is not None:
        if p[11][3] >= 0.5 and p[12][3] >= 0.5:
            mx = float((p[11][0] + p[12][0]) / 2)
            my = float((p[11][1] + p[12][1]) / 2 + 0.14)
            d = math.hypot(mx - cx, my - cy)
            if d < 0.25 and d < best_d:
                best_name, best_pt, best_d = "chest or torso", (mx, my), d

        for idx, label in _POSE_PARTS:
            if p[idx][3] >= 0.5:
                px, py = float(p[idx][0]), float(p[idx][1])
                if 0.03 <= px <= 0.97 and 0.03 <= py <= 0.97:
                    d = math.hypot(px - cx, py - cy)
                    if d < best_d:
                        best_name, best_pt, best_d = label, (px, py), d

    return best_name, best_pt


def _center_box_full(obs: Observation, frame_w: int, frame_h: int) -> tuple[int, int, int, int]:
    """Region around the center target (covering ~45% width, ~65% height) for clear lesion capture."""
    _, (nx, ny) = identify_body_part(obs)
    cx = (0.65 * 0.5 + 0.35 * nx) * frame_w
    cy = (0.65 * 0.5 + 0.35 * ny) * frame_h
    half_w = 0.22 * frame_w
    half_h = 0.30 * frame_h
    x0 = int(max(cx - half_w, 0))
    y0 = int(max(cy - half_h, 0))
    x1 = int(min(cx + half_w, frame_w))
    y1 = int(min(cy + half_h, frame_h))
    return (x0, y0, max(x1, x0 + 20), max(y1, y0 + 20))


def _draw_target_mark(obs: Observation, text: str):
    if not obs.width or not obs.height:
        return
    obs.marks = [{
        "kind": "site",
        "x": obs.width * 0.5,
        "y": obs.height * 0.5,
        "r": min(obs.width, obs.height) * 0.26,
        "text": text,
        "colour": (255, 255, 255),
    }]


def _make_verify_area(area_noun: str, target_hint: str):
    def verify(obs: Observation) -> Verdict:
        _draw_target_mark(obs, target_hint)
        has_hand = bool(obs.hands)
        has_pose = obs.pose is not None and any(obs.pose[i][3] >= 0.5 for i, _ in _POSE_PARTS)
        if not has_hand and not has_pose:
            return Verdict(State.NOT_STARTED, f"Please show your {area_noun} inside the circle.")
        part, _ = identify_body_part(obs)
        if obs.body_motion > CONFIG.body_max_motion:
            return Verdict(State.INCORRECT, f"Detected {part}. Please hold still.")
        return Verdict(State.CORRECT, f"Detected {part}. Get ready.")
    return verify


class AreaCountdownGuide:
    """3-2-1 spoken countdown before capturing the wound, burn, or allergy image."""

    def __init__(self, acquire_fn, target_hint: str, countdown_s: float = 3.0):
        self.acquire_fn = acquire_fn
        self.target_hint = target_hint
        self.countdown_s = countdown_s
        self.started = None
        self.last_count = None

    def update(self, obs: Observation, now: float, quality_ok: bool, qmsg: str) -> GuideUpdate:
        _draw_target_mark(obs, self.target_hint)
        if self.started is None:
            self.started = now
        elapsed = max(now - self.started, 0.0)
        rem = max(int(math.ceil(self.countdown_s - elapsed)), 0)
        progress = min(elapsed / max(self.countdown_s, 0.1), 1.0)

        if elapsed < self.countdown_s:
            speak = ""
            if rem != self.last_count and rem > 0:
                self.last_count = rem
                speak = f"Taking image in {rem}" if rem == int(self.countdown_s) else str(rem)
            part, _ = identify_body_part(obs)
            return GuideUpdate(
                State.CORRECT,
                f"Detected {part}. Taking image in {rem}...",
                progress,
                speak=speak,
            )

        res = self.acquire_fn(obs)
        if res.ok:
            return GuideUpdate(State.COMPLETED, "Photo captured.", 1.0, "Photo captured.", done=True, result=res)
        return GuideUpdate(State.UNCERTAIN, res.message, 0.0, res.message, done=True, result=res)

    def ui(self) -> dict:
        return {"active": True, "kind": "area_countdown"}


def _make_area_steps(ctx, exam_kind: str, title: str, noun: str, output_label: str, target_hint: str):
    def acquire(obs: Observation):
        if obs.frame_full is None:
            return AcquireResult(False, "I could not get a picture. Please try again.")
        H, W = obs.frame_full.shape[:2]
        part, _ = identify_body_part(obs)
        box = _center_box_full(obs, W, H)
        return ctx.capturer.capture_region(
            obs,
            output_label,
            noun,
            box,
            {"exam_type": exam_kind, "body_part": part, "input_label": output_label},
            min_px=160,
        )

    return [
        Step(
            f"{exam_kind}_position",
            title,
            f"Show the {noun} inside the circle on the screen.",
            _make_verify_area(noun, target_hint),
            0.8,
            exam_kind,
            needs=("pose", "hand"),
            grace_s=0.4,
            forgive_s=0.4,
        ),
        Step(
            exam_kind,
            "Capture photo (3, 2, 1)",
            "Hold steady. Image is going to be taken in 3, 2, 1.",
            lambda obs: Verdict(State.CORRECT),
            0.0,
            exam_kind,
            needs=("pose", "hand"),
            output=output_label,
            controller=lambda attempt: AreaCountdownGuide(acquire, target_hint, countdown_s=3.0),
        ),
    ]


def wound_steps(ctx):
    return _make_area_steps(ctx, "wound", "Show wound or injury", "wound or injured area", "wound", "Wound here")


def burn_steps(ctx):
    return _make_area_steps(ctx, "burn", "Show burn area", "burn area", "burn", "Burn here")


def allergy_steps(ctx):
    return _make_area_steps(ctx, "allergy", "Show allergy or rash", "allergy or rash area", "skin", "Allergy here")


def pain_area_steps(ctx):
    return _make_area_steps(
        ctx,
        "pain_area",
        "Show painful area",
        "painful area (knee, leg, hand, or joint)",
        "pain_area",
        "Pain area here",
    )
