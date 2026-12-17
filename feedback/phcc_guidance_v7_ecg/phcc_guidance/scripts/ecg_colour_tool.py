"""Find the right colour settings for the real ECG electrodes.

Run:  python scripts\ecg_colour_tool.py
A camera window opens. Hold an electrode in view and CLICK on it. The tool prints the colour at that spot and a
suggested setting to paste into `ecg_electrodes` in phcc/config.py. Click several times (different lighting) and
use the lowest and highest values. Press Q to quit.
"""
import pathlib
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from phcc.camera import open_camera
from phcc.config import CONFIG

samples = []


def on_click(event, x, y, flags, frame_holder):
    if event != cv2.EVENT_LBUTTONDOWN or frame_holder.get("frame") is None:
        return
    hsv = cv2.cvtColor(frame_holder["frame"], cv2.COLOR_BGR2HSV)
    patch = hsv[max(y - 4, 0):y + 5, max(x - 4, 0):x + 5].reshape(-1, 3)
    h, s, v = [int(np.median(patch[:, i])) for i in range(3)]
    samples.append((h, s, v))
    print(f"clicked: H={h} S={s} V={v}")
    hs = [t[0] for t in samples]
    lo_h, hi_h = max(min(hs) - 8, 0), min(max(hs) + 8, 179)
    lo_s = max(min(t[1] for t in samples) - 50, 40)
    lo_v = max(min(t[2] for t in samples) - 60, 40)
    print(f"   suggested hsv: (((({lo_h}, {lo_s}, {lo_v}), ({hi_h}, 255, 255)),)   (red wraps around 0/179: use two ranges)")


cap = open_camera(CONFIG, set_resolution=False)
holder = {}
cv2.namedWindow("ecg colour tool")
cv2.setMouseCallback("ecg colour tool", on_click, holder)
while True:
    ok, frame = cap.read()
    if not ok:
        break
    holder["frame"] = frame
    cv2.imshow("ecg colour tool", frame)
    if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q")):
        break
cap.release()
cv2.destroyAllWindows()
