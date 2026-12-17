"""Wound, Burn, and Allergy / Skin photo acquisition with automatic body-part identification.

Guides the patient to show the affected area inside the center target ring on camera, identifies the
closest visible body part from MediaPipe pose/hand landmarks (e.g. left/right hand, forearm, face,
shoulder, chest, leg), checks steadiness and quality, and saves the crop under:
  - wound   -> images/wound.jpg  (Supabase input_label: 'wound')
  - burn    -> images/burn.jpg   (Supabase input_label: 'burn')
  - allergy -> images/skin.jpg   (Supabase input_label: 'skin')
"""
import math

from ..acquisition import AcquireResult
from ..config import CONFIG
from ..observation import Observation
from ..workflow import State, Step, Verdict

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

    # Prefer hand landmarks if a hand is clearly held up near the center
    for hand in (obs.hands or []):
        hx = float(hand[:, 0].mean())
        hy = float(hand[:, 1].mean())
        d = math.hypot(hx - cx, hy - cy)
        if d < 0.35 and d < best_d:
            side = "right" if hx < 0.5 else "left"
            best_name, best_pt, best_d = f"{side} hand", (hx, hy), d

    p = obs.pose
    if p is not None:
        # Check chest midpoint if both shoulders are visible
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
    """Square-ish region around the center target (covering ~45% width, ~65% height) for clear lesion capture."""
    _, (nx, ny) = identify_body_part(obs)
    # Keep box centered on the target area, nudged slightly toward the detected part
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
        return Verdict(State.CORRECT, f"Detected {part}. Hold still to capture.")
    return verify


def _make_area_steps(ctx, exam_kind: str, title: str, noun: str, output_label: str, target_hint: str):
    instruction = f"Show the {noun} inside the circle on the screen and hold steady."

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
            exam_kind,
            title,
            instruction,
            _make_verify_area(noun, target_hint),
            1.5,
            exam_kind,
            needs=("pose", "hand"),
            acquire=acquire,
            output=output_label,
            grace_s=0.6,
            forgive_s=0.5,
        )
    ]


def wound_steps(ctx):
    return _make_area_steps(ctx, "wound", "Show wound or injury", "wound or injured area", "wound", "Wound here")


def burn_steps(ctx):
    return _make_area_steps(ctx, "burn", "Show burn area", "burn area", "burn", "Burn here")


def allergy_steps(ctx):
    return _make_area_steps(ctx, "allergy", "Show allergy or rash", "allergy or rash area", "skin", "Allergy here")
