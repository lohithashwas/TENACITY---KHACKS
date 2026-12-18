"""Image quality checks. Pure functions, no I/O, nothing written to disk."""
from dataclasses import dataclass, field
import cv2


@dataclass
class QualityReport:
    blocking: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    metrics: dict = field(default_factory=dict)


def assess(img_bgr) -> QualityReport:
    r = QualityReport()
    h, w = img_bgr.shape[:2]
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    bright = float(gray.mean())
    glare = float((gray >= 250).mean())
    r.metrics = {"width": w, "height": h, "sharpness": round(sharp, 1),
                 "brightness": round(bright, 1), "glare_fraction": round(glare, 3)}

    if sharp < 35:
        r.blocking.append("Image is blurry. Hold the card steady and let the camera focus.")
    elif sharp < 80:
        r.warnings.append("Image is slightly soft; OCR may be less reliable.")
    if bright < 50:
        r.blocking.append("Image is too dark. Add light.")
    elif bright < 80:
        r.warnings.append("Lighting is dim.")
    elif bright > 238:
        r.warnings.append("Image is very bright / overexposed.")
    if glare > 0.70:
        r.blocking.append("Heavy glare or reflection. Tilt the card to remove it.")
    elif glare > 0.45:
        r.warnings.append("Some glare detected. Tilt the card slightly if the number is hard to read.")
    return r
