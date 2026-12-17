import numpy as np
from phcc.exams import demo
from phcc.observation import Observation
from phcc.workflow import State


def face(cx=0.5, width=0.3, yaw=0.5, cy=0.5):
    f = np.zeros((478, 3))
    f[234] = [cx - width / 2, cy, 0]
    f[454] = [cx + width / 2, cy, 0]
    f[1] = [f[234][0] + yaw * width, cy, 0]
    return f


def test_face_cases():
    v = lambda **k: demo.verify_face(Observation(face=face(**k))).state
    assert demo.verify_face(Observation()).state == State.NOT_STARTED
    assert v() == State.CORRECT
    assert v(width=0.07) == State.INCORRECT
    assert v(width=0.7) == State.INCORRECT
    assert v(cx=0.9) == State.INCORRECT
    assert v(yaw=0.8) == State.INCORRECT


def test_hand_cases():
    inside = np.full((21, 3), 0.5)
    edge = inside.copy(); edge[4] = [1.05, 0.5, 0]
    assert demo.verify_hand(Observation()).state == State.NOT_STARTED
    assert demo.verify_hand(Observation(hands=[inside])).state == State.CORRECT
    assert demo.verify_hand(Observation(hands=[edge])).state == State.INCORRECT


def test_posture_cases():
    p = np.zeros((33, 4)); p[11] = [0.4, 0.6, 0, 0.9]; p[12] = [0.6, 0.6, 0, 0.9]
    assert demo.verify_posture(Observation(pose=p)).state == State.CORRECT
    p[12][1] = 0.7
    assert demo.verify_posture(Observation(pose=p)).state == State.INCORRECT
    p[12][3] = 0.1
    assert demo.verify_posture(Observation(pose=p)).state == State.UNCERTAIN
    assert demo.verify_posture(Observation()).state == State.UNCERTAIN


def test_wide_angle_face_size_now_accepted():
    # a face about 12% of the frame width (typical for the HP wide-angle webcam at arm's length+)
    assert demo.verify_face(Observation(face=face(width=0.12))).state == State.CORRECT
    assert demo.verify_face(Observation(face=face(width=0.07))).state == State.INCORRECT


def test_each_step_declares_models():
    needs = {s.id: s.needs for s in demo.camera_check_steps()}
    assert needs == {"face": ("face",), "hand": ("hand",), "posture": ("pose",)}
