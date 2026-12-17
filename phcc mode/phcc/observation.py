"""What the vision layer reports for one frame. Verifiers only ever see this."""
from dataclasses import dataclass, field
from typing import Any, Optional
import numpy as np


@dataclass
class Observation:
    width: int = 0
    height: int = 0
    face: Optional[np.ndarray] = None            # (478, 3) normalised x, y, z
    face_blendshapes: dict = field(default_factory=dict)   # e.g. {"jawOpen": 0.4}
    hands: list = field(default_factory=list)    # list of (21, 3) normalised arrays
    pose: Optional[np.ndarray] = None            # (33, 4) x, y, z, visibility
    quality: dict = field(default_factory=dict)  # brightness, contrast, sharpness
    timestamp: float = 0.0
    # derived by the pipeline
    face_width: float = 0.0               # cheek-to-cheek width as a fraction of frame width
    distance_trend: str = "steady"        # "away" | "closer" | "steady"
    face_lost_recently: bool = False      # a face was seen a moment ago and is now gone
    motion: float = 0.0                   # recent nose travel as a fraction of face width
    mouth_open: float = 0.0               # inner-lip gap as a fraction of face height
    tongue_fraction: float = 0.0          # tongue-like pixels below the lower lip (0 to 1)
    frame: Any = None                     # downscaled BGR frame the models saw
    frame_full: Any = None                # full-resolution BGR frame (used for saved photos)
    shoulder_width: float = 0.0           # shoulder-to-shoulder width as a fraction of frame width
    body_trend: str = "steady"            # "away" | "closer" | "steady" (from shoulder width)
    body_motion: float = 0.0              # recent nose travel as a fraction of shoulder width
    pose_lost_recently: bool = False
    rois: dict = field(default_factory=dict)   # regions being analysed (normalised), drawn in the debug overlay
    eye_feat: Any = None                  # [iris x ratio, iris y ratio, head yaw proxy, head pitch proxy]
    eye_open: float = 0.0                 # smaller of the two eyes' lid-gap ratios
    head_yaw: float = 0.5                 # 0.5 = facing the camera
    gaze: Any = None                      # (x, y) predicted screen position, fraction of the window, or None
    gaze_disp: float = 0.0                # recent spread of the gaze estimate
    electrodes: dict = field(default_factory=dict)   # name -> {"x","y","area"} in analysis-frame pixels
    marks: list = field(default_factory=list)         # circles to draw on the picture: {"kind","x","y","r","text","colour"} (frame pixels)
