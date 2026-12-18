"""Local, offline OCR using RapidOCR (ONNX Runtime). Models ship inside the pip package."""
from functools import lru_cache
import cv2


@lru_cache(maxsize=1)
def _engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()


def run_ocr(img_bgr):
    """Return list of {text, conf, box}. Raw text is never logged or persisted."""
    result, _ = _engine()(img_bgr)
    return [{"text": t, "conf": float(c), "box": b} for b, t, c in (result or [])]


def enhance(img_bgr):
    """Fallback variant: upscale + CLAHE contrast normalisation (no content changes)."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=1.6, fy=1.6, interpolation=cv2.INTER_CUBIC)
    gray = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(gray)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
