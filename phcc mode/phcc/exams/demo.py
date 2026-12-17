"""Wave 0 demo exam: proves face, hand, pose and quality checks drive the workflow.
Not a medical examination. Real exam modules follow the same pattern."""
import numpy as np

from ..config import CONFIG
from ..observation import Observation
from ..workflow import Step, State, Verdict
from .common import face_framing

# MediaPipe face-mesh indices
NOSE, LEFT_CHEEK, RIGHT_CHEEK = 1, 234, 454
# MediaPipe pose indices
POSE_NOSE, L_SHOULDER, R_SHOULDER = 0, 11, 12


def verify_face(obs: Observation) -> Verdict:
    problem = face_framing(obs, CONFIG.face_min_width, CONFIG.face_max_width)
    return problem or Verdict(State.CORRECT, "Good. Hold still.")


def verify_hand(obs: Observation) -> Verdict:
    if not obs.hands:
        return Verdict(State.NOT_STARTED, "Please raise one hand in front of the camera.")
    for h in obs.hands:
        if np.all((h[:, 0] > 0.02) & (h[:, 0] < 0.98) & (h[:, 1] > 0.02) & (h[:, 1] < 0.98)):
            return Verdict(State.CORRECT, "Good. Hold still.")
    return Verdict(State.INCORRECT, "Please move your hand fully into the picture.")


def verify_posture(obs: Observation) -> Verdict:
    p = obs.pose
    if p is None or p[L_SHOULDER][3] < 0.6 or p[R_SHOULDER][3] < 0.6:
        return Verdict(State.UNCERTAIN, "I cannot see both shoulders. Please sit back a little.")
    if abs(p[L_SHOULDER][1] - p[R_SHOULDER][1]) > 0.05:
        return Verdict(State.INCORRECT, "Please sit upright with your shoulders level.")
    return Verdict(State.CORRECT, "Good. Hold still.")


def camera_check_steps(ctx=None):
    return [
        Step("face", "Face the camera", "Please look straight at the camera.", verify_face, 1.5, "face", needs=("face",)),
        Step("hand", "Raise a hand", "Now raise one hand so the camera can see it.", verify_hand, 1.5, "hand", needs=("hand",)),
        Step("posture", "Sit upright", "Please sit upright with both shoulders visible.", verify_posture, 2.0, "shoulders", needs=("pose",)),
    ]
