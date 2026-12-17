"""Breathing assessment: sit upright, (optional) finger on the sensor, then paced breathing watched by the camera."""
import numpy as np

from .. import oral
from ..breathing import BreathingGuide
from ..config import CONFIG
from ..observation import Observation
from ..workflow import State, Step, Verdict

L_SH, R_SH, NOSE = 11, 12, 0


def verify_sit(obs: Observation) -> Verdict:
    """Posture proxy from a front camera: shoulders visible, level, centred, head over shoulders, chest in view.
    A front camera cannot see whether the back touches the chair; that needs another sensor or camera."""
    p = obs.pose
    if p is None or p[L_SH][3] < 0.6 or p[R_SH][3] < 0.6:
        if obs.pose_lost_recently:
            return Verdict(State.NOT_STARTED, "You have moved out of view. Please sit in front of the camera.")
        return Verdict(State.UNCERTAIN, "I cannot see both shoulders. Please sit in front of the camera.")
    sw = abs(p[L_SH][0] - p[R_SH][0])
    cx = (p[L_SH][0] + p[R_SH][0]) / 2
    cy = (p[L_SH][1] + p[R_SH][1]) / 2
    if sw < CONFIG.shoulder_min_width or (sw < CONFIG.shoulder_min_width * 1.2 and obs.body_trend == "away"):
        if obs.body_trend == "away":
            return Verdict(State.INCORRECT, "You are moving away. Please sit closer.")
        return Verdict(State.INCORRECT, "Please sit a little closer to the camera.")
    if sw > CONFIG.shoulder_max_width:
        return Verdict(State.INCORRECT, "Please sit back a little.")
    if abs(p[L_SH][1] - p[R_SH][1]) / sw > 0.12:
        return Verdict(State.INCORRECT, "Please sit upright with your shoulders level.")
    if abs(cx - 0.5) > 0.2 or abs(p[NOSE][0] - cx) / sw > 0.30:
        return Verdict(State.INCORRECT, "Please sit in the middle, with your head over your shoulders.")
    if cy + 0.40 * sw > 0.98:
        return Verdict(State.UNCERTAIN, "I cannot see your chest. Please sit back a little.")
    return Verdict(State.CORRECT, "Good. Stay like that.")


def make_verify_finger(ctx):
    def verify_finger(obs: Observation) -> Verdict:
        if not obs.hands:
            return Verdict(State.NOT_STARTED, "Please place one finger in the sensor. I need to see your hand.")
        h = obs.hands[0]
        if not np.all((h[:, 0] > 0.02) & (h[:, 0] < 0.98) & (h[:, 1] > 0.02) & (h[:, 1] < 0.98)):
            return Verdict(State.INCORRECT, "Please keep your hand inside the picture.")
        dev = getattr(ctx, "oximeter", None)
        if dev is not None and not dev.finger_present():
            return Verdict(State.INCORRECT, "Please push your finger further into the sensor.")
        return Verdict(State.CORRECT, "Good. Keep your hand still.")
    return verify_finger


def breathing_steps(ctx):
    n = CONFIG.breath_cycles
    steps = [Step("sit", "Sit upright", "Please sit on the chair, sit upright and rest your back against the chair.",
                  verify_sit, 3.0, "shoulders", needs=("pose",))]
    if CONFIG.breathing_finger_step:
        steps.append(Step("finger", "Finger on the sensor", "Please place your finger inside the sensor and keep your hand still.",
                          make_verify_finger(ctx), 2.0, "hand", needs=("hand",)))
    steps.append(Step(
        "breathe", "Breathe with the guide",
        f"Now we will breathe together. Breathe in slowly as the circle grows, and out slowly as it shrinks. We will do {n} breaths.",
        lambda obs: Verdict(State.CORRECT), 0.0, "lungs", needs=("pose",), output="breathing",
        controller=lambda attempt: BreathingGuide(CONFIG, attempt, ctx.capturer, verify_sit)))
    return steps
