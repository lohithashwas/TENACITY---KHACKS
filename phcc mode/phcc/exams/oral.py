"""Wave 1: mouth and tongue photo acquisition. Guidance and clean pictures only, no interpretation."""
from .. import oral
from ..config import CONFIG
from ..observation import Observation
from ..workflow import State, Step, Verdict
from .common import face_framing


def verify_close_face(obs: Observation) -> Verdict:
    problem = face_framing(obs, CONFIG.mouth_face_min_width, CONFIG.face_max_width)
    return problem or Verdict(State.CORRECT, "Good. Hold still.")


def _still_and_framed(obs: Observation):
    problem = face_framing(obs, CONFIG.mouth_face_min_width, CONFIG.face_max_width)
    if problem:
        return problem
    if not oral.mouth_in_frame(obs.face):
        return Verdict(State.INCORRECT, "Please keep your whole mouth inside the picture.")
    return None


def verify_mouth(obs: Observation) -> Verdict:
    problem = _still_and_framed(obs)
    if problem:
        return problem
    r = obs.mouth_open
    if r < 0.02:
        return Verdict(State.INCORRECT, "Please open your mouth.")
    if r < CONFIG.mouth_open_min:
        return Verdict(State.INCORRECT, "Please open your mouth wider.")
    if obs.motion > CONFIG.max_motion:
        return Verdict(State.INCORRECT, "Please hold still.")
    return Verdict(State.CORRECT, "Good. Keep your mouth open.")


def verify_tongue(obs: Observation) -> Verdict:
    problem = _still_and_framed(obs)
    if problem:
        return problem
    if obs.mouth_open < CONFIG.tongue_open_min:
        return Verdict(State.INCORRECT, "Please open your mouth.")
    if obs.tongue_fraction < CONFIG.tongue_min_fraction:
        return Verdict(State.INCORRECT, "Please stick your tongue out as far as is comfortable.")
    if obs.motion > CONFIG.max_motion:
        return Verdict(State.INCORRECT, "Please hold still.")
    return Verdict(State.CORRECT, "Good. Keep your tongue out.")


def _position_step():
    return Step("position", "Position your face", "Please sit so your face fills the picture, and look at the camera.",
                verify_close_face, 1.0, "face", needs=("face",))


def _mouth_step(ctx):
    return Step("mouth", "Open your mouth", "Now open your mouth wide and hold it open.",
                verify_mouth, 1.2, "mouth", needs=("face",), output="mouth",
                acquire=lambda obs: ctx.capturer.capture(obs, "mouth", "mouth"))


def _tongue_step(ctx):
    return Step("tongue", "Stick out your tongue", "Open your mouth and stick your tongue out. Hold it there.",
                verify_tongue, 1.2, "tongue", needs=("face",), output="tongue",
                acquire=lambda obs: ctx.capturer.capture(obs, "tongue", "tongue", extend_down=0.6))


def mouth_steps(ctx):
    return [_position_step(), _mouth_step(ctx)]


def tongue_steps(ctx):
    return [_position_step(), _tongue_step(ctx)]


def oral_steps(ctx):
    return [_position_step(), _mouth_step(ctx), _tongue_step(ctx)]
