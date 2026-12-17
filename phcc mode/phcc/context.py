from dataclasses import dataclass
from typing import Any

from .config import Config


@dataclass
class ExamContext:
    cfg: Config
    session: str
    capturer: Any = None      # phcc.acquisition.Capturer
    gaze: Any = None          # phcc.eye.GazeEstimator (eye exam)
    ecg_mode: str = "chest"   # "chest" (chest & stomach) | "limbs"
    patient_id: Any = None
    triage_reason: Any = None
    interview_id: Any = None
