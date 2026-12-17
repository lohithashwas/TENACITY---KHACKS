"""Saves photos and decides whether each one is good enough. Every attempt is kept with its quality numbers."""
import json
import time
from dataclasses import dataclass, field

import cv2

from . import oral, quality
from .config import CONFIG, Config
from .observation import Observation


@dataclass
class AcquireResult:
    ok: bool
    message: str = ""
    data: dict = field(default_factory=dict)


class Capturer:
    def __init__(self, cfg: Config = CONFIG, session: str = "nosession"):
        self.cfg, self.session = cfg, session
        self.session_dir = cfg.capture_dir / session
        self.dir = self.session_dir / "attempts"          # every try, accepted or not
        self.attempts = {}

    def capture(self, obs: Observation, label: str, region: str, extend_down: float = 0.0) -> AcquireResult:
        """Mouth / tongue photo."""
        if obs.frame_full is None or obs.face is None:
            return AcquireResult(False, "I could not see your face clearly. Please try again.")
        H, W = obs.frame_full.shape[:2]
        box = oral.roi_box(obs.face, W, H, pad=0.5, extend_down=extend_down)
        return self._store(obs, label, region, box, self.cfg.capture_min_roi_px,
                           {"mouth_open": round(obs.mouth_open, 3), "tongue_fraction": round(obs.tongue_fraction, 3)})

    def capture_eye(self, obs: Observation, label: str, which: str, extra: dict = None, force: bool = False) -> AcquireResult:
        """Eye photo. which: 'both', 'left' or 'right' (the patient's own left and right)."""
        from . import eye
        if obs.frame_full is None or obs.face is None:
            return AcquireResult(False, "I could not see your face clearly. Please try again.")
        if obs.eye_open < self.cfg.eye_open_min:
            return AcquireResult(False, "Your eyes were closed in the picture. Please keep your eyes open.")
        H, W = obs.frame_full.shape[:2]
        box = eye.eye_box(obs.face, W, H, which)
        min_px = self.cfg.eye_min_roi_both_px if which == "both" else self.cfg.eye_min_roi_single_px
        meta = {"eye": which, "eye_open": round(obs.eye_open, 3), "head_yaw": round(obs.head_yaw, 3),
                "gaze": [round(x, 3) for x in obs.gaze] if obs.gaze else None, **(extra or {})}
        noun = "eyes" if which == "both" else f"{which} eye"
        return self._store(obs, label, noun, box, min_px, meta,
                           min_contrast=self.cfg.eye_min_contrast, min_sharpness=self.cfg.eye_min_sharpness, force=force)

    def capture_region(self, obs: Observation, label: str, noun: str, box, extra: dict = None, min_px: int = 200) -> AcquireResult:
        """Documentation picture of a region (box in full-resolution pixels), with lenient quality limits."""
        if obs.frame_full is None:
            return AcquireResult(False, "I could not get a picture. Please try again.")
        return self._store(obs, label, noun, box, min_px, extra or {}, min_contrast=self.cfg.eye_min_contrast,
                           min_sharpness=self.cfg.eye_min_sharpness)

    def _store(self, obs, label, noun, box, min_px, extra, min_contrast=None, min_sharpness=None, force=False):
        full = obs.frame_full
        H, W = full.shape[:2]
        x0, y0, x1, y1 = box
        crop = full[y0:y1, x0:x1]
        self.dir.mkdir(parents=True, exist_ok=True)
        n = self.attempts[label] = self.attempts.get(label, 0) + 1

        q = {k: round(v, 1) for k, v in quality.assess_normalised(crop).items()}
        quality_ok, msg = quality.capture_verdict(q, x1 - x0, noun, self.cfg, min_px, min_contrast, min_sharpness)
        # Never trap the patient: after enough tries (or on request) the picture is kept but flagged.
        accepted = quality_ok or force or n >= self.cfg.max_capture_attempts
        if accepted and not quality_ok:
            msg = (msg + " (kept anyway, lower quality)").strip()

        base = f"{label}_try{n}"
        cv2.imwrite(str(self.dir / f"{base}_full.jpg"), full, [cv2.IMWRITE_JPEG_QUALITY, 95])
        cv2.imwrite(str(self.dir / f"{base}_crop.jpg"), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
        meta = {"label": label, "attempt": n, "accepted": accepted, "quality_ok": quality_ok, "reason": msg, "quality": q,
                "roi_px": [x1 - x0, y1 - y0], "roi_box": [x0, y0, x1, y1], "frame_px": [W, H],
                "face_width": round(obs.face_width, 3), "timestamp": time.time(), **extra}
        (self.dir / f"{base}.json").write_text(json.dumps(meta, indent=2))
        data = {"label": label, "attempt": n, "quality": q, "quality_ok": quality_ok,
                "url": f"/results/{self.session}/attempts/{base}_crop.jpg",
                "full_url": f"/results/{self.session}/attempts/{base}_full.jpg",
                "crop_file": f"attempts/{base}_crop.jpg", "full_file": f"attempts/{base}_full.jpg",
                "meta_file": f"attempts/{base}.json"}
        return AcquireResult(accepted, "" if accepted else msg, data)

    def save_json(self, name: str, payload: dict) -> str:
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / name).write_text(json.dumps(payload, indent=2))
        return f"/results/{self.session}/attempts/{name}"
