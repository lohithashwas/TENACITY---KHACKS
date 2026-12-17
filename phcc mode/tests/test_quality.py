import numpy as np
import cv2
from phcc import quality


def textured(brightness=120):
    rng = np.random.default_rng(0)
    img = rng.integers(0, 255, (360, 640), dtype=np.uint8)
    img = cv2.convertScaleAbs(img, alpha=0.6, beta=brightness - 76)
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


def test_good_image_passes():
    ok, msg = quality.verdict(quality.assess(textured(120)))
    assert ok, msg


def test_dark_image_fails():
    ok, msg = quality.verdict(quality.assess(textured(10)))
    assert not ok and "dark" in msg


def test_blur_detected():
    blurred = cv2.GaussianBlur(textured(120), (31, 31), 0)
    ok, msg = quality.verdict(quality.assess(blurred))
    assert not ok


def test_roi():
    q = quality.assess(textured(120), roi=(10, 10, 200, 200))
    assert q["sharpness"] > 0
