"""Eye examination: calibrate gaze with dots, then capture eye images at guided gaze positions.

Proposed protocol (needs clinical approval): position face, calibrate (9 dots), centre gaze both-eye image,
four gaze positions (left, right, up, down) with a both-eye image each, then a left-eye and a right-eye crop.
"""
import math

from ..config import CONFIG
from ..eye import EyeCalibration
from ..observation import Observation
from ..workflow import State, Step, Verdict
from .common import face_framing

CENTRE = (0.5, 0.5)


def eye_framing(obs: Observation):
    """Looser than the other exams: the patient may lean a little and turn the head slightly while looking around."""
    return face_framing(obs, CONFIG.eye_face_min_width, CONFIG.eye_face_max_width,
                        yaw=CONFIG.eye_yaw_range, cx=(0.25, 0.75), cy=(0.2, 0.8))


def verify_position(obs: Observation) -> Verdict:
    return eye_framing(obs) or Verdict(State.CORRECT, "Good. Hold still.")


def make_verify_gaze(ctx, target):
    def verify(obs: Observation) -> Verdict:
        problem = eye_framing(obs)
        if problem:
            return problem
        if obs.eye_open < CONFIG.eye_open_min:
            return Verdict(State.UNCERTAIN, "Please keep your eyes open.")
        if obs.motion > CONFIG.eye_max_motion:
            return Verdict(State.INCORRECT, "Please keep your head still and move only your eyes.")
        est = ctx.gaze
        if est is not None and est.usable:
            if obs.gaze is None:
                return Verdict(State.UNCERTAIN, "I cannot see your eyes clearly.")
            dx, dy = obs.gaze[0] - target[0], obs.gaze[1] - target[1]
            if math.hypot(dx, dy) > CONFIG.eye_gaze_tol:
                if abs(dx) >= abs(dy):
                    side = "right" if dx < 0 else "left"
                    return Verdict(State.INCORRECT, f"Please move your eyes a little to the {side}.")
                return Verdict(State.INCORRECT, "Please look a little " + ("lower." if dy < 0 else "higher."))
            if obs.gaze_disp > CONFIG.eye_fix_std:
                return Verdict(State.INCORRECT, "Please keep looking at the dot without moving your eyes.")
        return Verdict(State.CORRECT, "Good. Keep looking at the dot.")
    return verify


def _gaze_step(ctx, sid, title, instruction, target, label, which, hold=None):
    def acquire(obs):
        est = ctx.gaze
        extra = {"target": list(target), "gaze_verified": bool(est is not None and est.usable),
                 "calibration_error": None if est is None else est.error}
        return ctx.capturer.capture_eye(obs, label, which, extra)
    def fallback(obs):
        # Could not confirm the gaze in time: take the picture anyway and say so in the record.
        extra = {"target": list(target), "gaze_verified": False, "taken_by": "timeout_fallback",
                 "calibration_error": None if ctx.gaze is None else ctx.gaze.error}
        return ctx.capturer.capture_eye(obs, label, which, extra, force=True)
    return Step(sid, title, instruction, make_verify_gaze(ctx, target), hold or CONFIG.eye_hold_s, "eye",
                needs=("face",), acquire=acquire, target=target, grace_s=CONFIG.eye_grace_s,
                output=label, forgive_s=CONFIG.eye_forgive_s, timeout_s=CONFIG.eye_timeout_s, fallback=fallback)


def eye_steps(ctx):
    from ..eye import GazeEstimator
    ctx.gaze = GazeEstimator()
    steps = [
        Step("position", "Position your face", "Please sit so your face fills the picture, and look at the camera.",
             verify_position, 1.5, "face", needs=("face",)),
        Step("calibrate", "Follow the dots",
             "Keep your head still. Follow the dot with your eyes only. It will move around the screen.",
             lambda obs: Verdict(State.CORRECT), 0.0, "eye", needs=("face",), output="eye_calibration",
             controller=lambda attempt: EyeCalibration(CONFIG, attempt, ctx)),
        _gaze_step(ctx, "centre", "Look at the dot", "Look at the dot in the middle of the screen. Keep still.",
                   CENTRE, "both_centre", "both"),
    ]
    for name, pos in CONFIG.eye_positions:
        steps.append(_gaze_step(ctx, f"look_{name}", f"Look {name}", f"Now look at the dot. Keep your head still.",
                                pos, f"both_{name}", "both"))
    steps.append(_gaze_step(ctx, "left_eye", "Left eye", "Look at the dot in the middle. We will take a picture of your left eye.",
                            CENTRE, "left_eye", "left", hold=1.2))
    steps.append(_gaze_step(ctx, "right_eye", "Right eye", "Keep looking at the dot. Now we take a picture of your right eye.",
                            CENTRE, "right_eye", "right", hold=1.2))
    return steps
