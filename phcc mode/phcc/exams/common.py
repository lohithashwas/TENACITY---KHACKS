"""Checks shared by several exams."""
from ..config import CONFIG
from ..observation import Observation
from ..workflow import State, Verdict

NOSE, LEFT_CHEEK, RIGHT_CHEEK = 1, 234, 454


def face_framing(obs: Observation, min_w: float, max_w: float, yaw=(0.38, 0.62), cx=(0.33, 0.67), cy=(0.28, 0.72)):
    """Return a corrective Verdict, or None when the face is well placed and looking at the camera."""
    f = obs.face
    if f is None:
        if obs.face_lost_recently:
            return Verdict(State.NOT_STARTED, "You have moved out of view. Please come back and face the camera.")
        return Verdict(State.NOT_STARTED, "Please look at the camera so that I can see your face.")

    width = abs(f[RIGHT_CHEEK][0] - f[LEFT_CHEEK][0])
    fx = (f[RIGHT_CHEEK][0] + f[LEFT_CHEEK][0]) / 2
    fy = f[NOSE][1]

    if width < min_w or (width < min_w * 1.2 and obs.distance_trend == "away"):
        if obs.distance_trend == "away":
            return Verdict(State.INCORRECT, "You are moving away. Please move closer.")
        return Verdict(State.INCORRECT, "Please move a little closer to the camera.")
    if width > max_w:
        if obs.distance_trend == "closer":
            return Verdict(State.INCORRECT, "You are getting too close. Please move back.")
        return Verdict(State.INCORRECT, "Please move back a little.")
    if not (cx[0] < fx < cx[1]) or not (cy[0] < fy < cy[1]):
        return Verdict(State.INCORRECT, "Please move so your face is in the middle of the picture.")
    yaw_v = (f[NOSE][0] - f[LEFT_CHEEK][0]) / max(f[RIGHT_CHEEK][0] - f[LEFT_CHEEK][0], 1e-6)
    if not (yaw[0] < yaw_v < yaw[1]):
        return Verdict(State.INCORRECT, "Please face the camera directly.")
    return None
