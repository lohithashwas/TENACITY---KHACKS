"""Conventional (non-AI) image-quality checks."""
import cv2
import numpy as np

from .config import CONFIG, Config


def assess(bgr: np.ndarray, roi=None) -> dict:
    """Return brightness, contrast and sharpness. roi = (x0, y0, x1, y1) in pixels, optional."""
    if roi is not None:
        x0, y0, x1, y1 = roi
        bgr = bgr[max(y0, 0):y1, max(x0, 0):x1]
    if bgr.size == 0:
        return {"brightness": 0.0, "contrast": 0.0, "sharpness": 0.0}
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return {
        "brightness": float(gray.mean()),
        "contrast": float(gray.std()),
        "sharpness": float(cv2.Laplacian(gray, cv2.CV_64F).var()),
    }


def verdict(q: dict, cfg: Config = CONFIG):
    """Return (ok, message). The message says what to fix, in patient language."""
    if not q:
        return False, "Waiting for the camera."
    if q["brightness"] < cfg.min_brightness:
        return False, "It is too dark. Please move to a brighter spot or turn on a light."
    if q["brightness"] > cfg.max_brightness:
        return False, "It is too bright. Please avoid strong light behind or in front of you."
    if q["contrast"] < cfg.min_contrast:
        return False, "The picture is too flat. Please check the lighting."
    if q["sharpness"] < cfg.min_sharpness:
        return False, "The picture is blurry. Please hold still."
    return True, ""


def assess_normalised(bgr: np.ndarray, width: int = 256) -> dict:
    """Quality of a crop after resizing to a fixed width, so crops of different size are comparable."""
    if bgr.size == 0:
        return {"brightness": 0.0, "contrast": 0.0, "sharpness": 0.0}
    h, w = bgr.shape[:2]
    interp = cv2.INTER_AREA if w > width else cv2.INTER_LINEAR
    small = cv2.resize(bgr, (width, max(int(h * width / w), 1)), interpolation=interp)
    return assess(small)


def capture_verdict(q: dict, roi_px: int, region: str, cfg: Config = CONFIG, min_px: int = None,
                    min_contrast: float = None, min_sharpness: float = None):
    """Accept or reject a saved photo. Messages are in patient language."""
    if roi_px < (min_px if min_px is not None else cfg.capture_min_roi_px):
        return False, f"The {region} is too small in the picture. Please move a little closer."
    if q["brightness"] < cfg.capture_min_brightness:
        return False, f"The picture of your {region} is too dark. Please face a light."
    if q["brightness"] > cfg.capture_max_brightness:
        return False, f"The picture of your {region} is too bright. Please avoid strong light."
    if q["contrast"] < (min_contrast if min_contrast is not None else cfg.capture_min_contrast):
        return False, f"The picture of your {region} is too flat. Please check the lighting."
    if q["sharpness"] < (min_sharpness if min_sharpness is not None else cfg.capture_min_sharpness):
        return False, f"The picture of your {region} is blurry. Please hold very still."
    return True, ""
