"""Mouth and tongue geometry helpers (landmark-based plus a simple colour cue for the tongue)."""
import cv2
import numpy as np

LIPS_OUTER = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 185, 40, 39, 37, 0, 267, 269, 270, 409]
LIPS_INNER = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 191, 80, 81, 82, 13, 312, 311, 310, 415]
UPPER_INNER, LOWER_INNER = 13, 14
LOWER_OUTER, MOUTH_LEFT, MOUTH_RIGHT = 17, 61, 291
FOREHEAD, CHIN = 10, 152
CHEEK_A, CHEEK_B = 205, 425


def lip_points(face):
    return face[LIPS_OUTER + LIPS_INNER, :2]


def open_ratio(face) -> float:
    """Inner-lip gap divided by face height. About 0 when closed, 0.1 or more when wide open."""
    return float(abs(face[LOWER_INNER][1] - face[UPPER_INNER][1]) / max(abs(face[CHIN][1] - face[FOREHEAD][1]), 1e-6))


def mouth_in_frame(face, margin=0.02) -> bool:
    p = lip_points(face)
    return bool(np.all((p > margin) & (p < 1 - margin)))


def roi_box(face, w, h, pad=0.5, extend_down=0.0):
    """Pixel box (x0, y0, x1, y1) around the lips with padding; extend_down adds a share of the lip height below."""
    p = lip_points(face) * [w, h]
    x0, y0 = p.min(axis=0)
    x1, y1 = p.max(axis=0)
    bw, bh = x1 - x0, y1 - y0
    x0, x1 = x0 - pad * bw, x1 + pad * bw
    y0, y1 = y0 - pad * bh, y1 + pad * bh + extend_down * bh
    return (int(max(x0, 0)), int(max(y0, 0)), int(min(x1, w)), int(min(y1, h)))


def tongue_fraction(bgr, face, delta_a=10.0) -> float:
    """Share of the strip just below the lower lip that is redder than cheek skin.

    With the tongue resting inside the mouth this strip is chin skin (low value); with the tongue stuck
    out it is mostly tongue (high value). A heuristic to be validated on real faces, not a trained model.
    """
    h, w = bgr.shape[:2]
    px = lambda i: (face[i][0] * w, face[i][1] * h)
    (lx, _), (rx, _) = px(MOUTH_LEFT), px(MOUTH_RIGHT)
    mw = abs(rx - lx)
    if mw < 10:
        return 0.0
    lip_bottom = face[LOWER_OUTER][1] * h
    chin = face[CHIN][1] * h
    x0, x1 = int(min(lx, rx) + 0.2 * mw), int(max(lx, rx) - 0.2 * mw)
    y0, y1 = int(lip_bottom + 2), int(min(lip_bottom + 0.35 * mw, chin - 2))
    if x1 - x0 < 6 or y1 - y0 < 4 or y0 < 0 or y1 > h or x0 < 0 or x1 > w:
        return 0.0
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    skin = []
    for i in (CHEEK_A, CHEEK_B):
        cx, cy = int(px(i)[0]), int(px(i)[1])
        patch = lab[max(cy - 8, 0):cy + 8, max(cx - 8, 0):cx + 8, 1]
        if patch.size:
            skin.append(patch.mean())
    if not skin:
        return 0.0
    strip = lab[y0:y1, x0:x1, 1]
    return float(np.mean(strip > (np.mean(skin) + delta_a)))
