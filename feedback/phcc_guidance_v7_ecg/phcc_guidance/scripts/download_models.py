"""Download the MediaPipe model files into ./models (run once, needs internet)."""
import pathlib
import urllib.request

BASE = "https://storage.googleapis.com/mediapipe-models"
MODELS = {
    "pose_landmarker_lite.task": f"{BASE}/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
    "hand_landmarker.task": f"{BASE}/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task",
    "face_landmarker.task": f"{BASE}/face_landmarker/face_landmarker/float16/latest/face_landmarker.task",
}

dest = pathlib.Path(__file__).resolve().parent.parent / "models"
dest.mkdir(exist_ok=True)
for name, url in MODELS.items():
    target = dest / name
    if target.exists():
        print(f"already have {name}")
        continue
    print(f"downloading {name} ...")
    urllib.request.urlretrieve(url, target)
print("done")
