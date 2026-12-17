"""MediaPipe pose / hand / face landmarkers wrapped into one call, plus a debug overlay."""
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

from .observation import Observation

HAND_LINKS = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
              (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]
POSE_LINKS = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24)]


class Landmarkers:
    def __init__(self, model_dir):
        def base(name):
            path = model_dir / name
            if not path.exists():
                raise FileNotFoundError(f"Missing model {path}. Run: python scripts/download_models.py")
            return mp_python.BaseOptions(model_asset_path=str(path))

        video = mp_vision.RunningMode.VIDEO
        self.pose = mp_vision.PoseLandmarker.create_from_options(
            mp_vision.PoseLandmarkerOptions(base_options=base("pose_landmarker_lite.task"),
                                            running_mode=video, num_poses=1))
        self.hand = mp_vision.HandLandmarker.create_from_options(
            mp_vision.HandLandmarkerOptions(base_options=base("hand_landmarker.task"),
                                            running_mode=video, num_hands=2))
        self.face = mp_vision.FaceLandmarker.create_from_options(
            mp_vision.FaceLandmarkerOptions(base_options=base("face_landmarker.task"),
                                            running_mode=video, num_faces=1,
                                            output_face_blendshapes=False))   # not used, and costly
        self._last_ts = 0

    def process(self, bgr: np.ndarray, quality: dict, needs=("face", "hand", "pose")) -> Observation:
        h, w = bgr.shape[:2]
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        ts = max(int(cv2.getTickCount() / cv2.getTickFrequency() * 1000), self._last_ts + 1)
        self._last_ts = ts

        obs = Observation(width=w, height=h, quality=quality, timestamp=ts / 1000.0)

        if "pose" in needs:
            pr = self.pose.detect_for_video(image, ts)
            if pr.pose_landmarks:
                obs.pose = np.array([[l.x, l.y, l.z, l.visibility] for l in pr.pose_landmarks[0]])

        if "hand" in needs:
            hr = self.hand.detect_for_video(image, ts)
            obs.hands = [np.array([[l.x, l.y, l.z] for l in hand]) for hand in hr.hand_landmarks]

        if "face" in needs:
            fr = self.face.detect_for_video(image, ts)
            if fr.face_landmarks:
                obs.face = np.array([[l.x, l.y, l.z] for l in fr.face_landmarks[0]])
                if fr.face_blendshapes:
                    obs.face_blendshapes = {b.category_name: b.score for b in fr.face_blendshapes[0]}
        return obs


def draw_overlay(frame: np.ndarray, obs: Observation) -> np.ndarray:
    """Draw landmarks on a frame (developer view only)."""
    h, w = frame.shape[:2]

    def pt(p):
        return int(p[0] * w), int(p[1] * h)

    if obs.face is not None:
        for p in obs.face:
            cv2.circle(frame, pt(p), 1, (200, 220, 90), -1)
    if obs.pose is not None:
        for a, b in POSE_LINKS:
            if obs.pose[a][3] > 0.5 and obs.pose[b][3] > 0.5:
                cv2.line(frame, pt(obs.pose[a]), pt(obs.pose[b]), (255, 170, 60), 2)
        for i in (0, 11, 12, 13, 14, 15, 16, 23, 24):
            if obs.pose[i][3] > 0.5:
                cv2.circle(frame, pt(obs.pose[i]), 4, (255, 170, 60), -1)
    for hand in obs.hands:
        for a, b in HAND_LINKS:
            cv2.line(frame, pt(hand[a]), pt(hand[b]), (90, 90, 240), 2)
        for p in hand:
            cv2.circle(frame, pt(p), 3, (255, 255, 255), -1)
    for name, (x0, y0, x1, y1) in (obs.rois or {}).items():
        colour = (60, 200, 255) if name == "chest" else (200, 200, 200)
        cv2.rectangle(frame, (int(x0 * w), int(y0 * h)), (int(x1 * w), int(y1 * h)), colour, 2)
    return frame


def draw_guides(view, obs):
    """Draw the target ring and the electrodes the camera found, on the mirrored picture the patient sees."""
    if not obs.marks or not obs.width:
        return view
    h, w = view.shape[:2]
    k = w / obs.width
    for m in obs.marks:
        x, y, r = int(w - m["x"] * k), int(m["y"] * k), int(m["r"] * k)
        if m["kind"] == "site":
            for a in range(0, 360, 30):                         # dashed ring
                cv2.ellipse(view, (x, y), (r, r), 0, a, a + 18, m["colour"], 3)
            if m["text"]:
                cv2.putText(view, m["text"], (max(x - r, 4), max(y - r - 8, 16)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        else:
            cv2.circle(view, (x, y), r, m["colour"], 3)
    return view
