"""All tunable thresholds in one place. Values are starting points to be tuned on real tests."""
from dataclasses import dataclass
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    camera_index: int = 1             # fallback index when camera_name is not matched
    camera_name: str = "USB Camera"   # preferred external USB camera (DirectShow substring match)
    server_host: str = "127.0.0.1"
    server_port: int = 8005
    capture_width: int = 1280
    capture_height: int = 720
    process_width: int = 640          # frames are downscaled to this width for the models
    model_dir: pathlib.Path = ROOT / "models"
    db_path: pathlib.Path = ROOT / "data" / "phcc.sqlite3"
    capture_dir: pathlib.Path = ROOT / "data" / "results"     # one folder per examination session
    interview_dir: pathlib.Path = ROOT / "data" / "interviews" # Sahaaya voice interview JSON records
    assist_log: pathlib.Path = ROOT / "data" / "assist_requests.jsonl"
    ecg_trigger_log: pathlib.Path = ROOT / "data" / "ecg_triggers.jsonl"
    require_consent: bool = True

    # Offline voice_engine bridge (Whisper large-v3-turbo STT on 8006, MMS-TTS EN/TA on 8007)
    voice_engine_dir: pathlib.Path = pathlib.Path(
        __import__("os").environ.get("PHCC_VOICE_ENGINE_DIR")
        or str(ROOT.parent.parent.parent / "language engine" / "voice_engine")
    )
    voice_auto_start: bool = True
    voice_stt_port: int = 8006
    voice_tts_enabled: bool = False  # browser speechSynthesis is instant; set True only if offline MMS-TTS server is needed
    voice_tts_port: int = 8007

    # Supabase image upload & prediction job queue (credentials come strictly from env / .env)
    supabase_auto_upload: bool = True
    supabase_bucket: str = "medical-images"
    supabase_table: str = "prediction_jobs"

    # Second Supabase project for conversation Q&A messages (reduces load on main DB)
    conv_supabase_table: str = "conversation_messages"

    # Call-staff trigger. Leave the URL empty until a real system exists; then every
    # request is POSTed there as JSON. See phcc/notify.py for the other hook points.
    assist_webhook_url: str = ""
    assist_beep: bool = True          # audible beep on this computer (Windows)

    # image-quality gate (computed on the downscaled frame)
    min_brightness: float = 55.0
    max_brightness: float = 215.0
    min_contrast: float = 22.0
    min_sharpness: float = 20.0       # variance of Laplacian

    # face-size limits for the camera check (fraction of frame width between the cheeks)
    face_min_width: float = 0.10      # was 0.16; the wide-angle HP webcam makes faces small
    face_max_width: float = 0.55

    # distance / movement coaching
    trend_window_s: float = 1.5
    trend_away_ratio: float = 0.90    # face width fell by 10% or more in the window -> "moving away"
    trend_closer_ratio: float = 1.10
    lost_s: float = 3.0               # face seen this recently and now missing -> "moved out of view"
    max_motion: float = 0.12          # nose travel in 0.6 s, as a fraction of face width

    # mouth / tongue photos
    mouth_face_min_width: float = 0.22   # the patient must be much closer than for the camera check
    mouth_open_min: float = 0.07         # inner-lip gap as a fraction of face height
    tongue_open_min: float = 0.04
    tongue_delta_a: float = 10.0         # how much redder than cheek skin counts as tongue (Lab a*)
    tongue_min_fraction: float = 0.35    # share of the strip below the lower lip that must look like tongue
    capture_min_brightness: float = 60.0
    capture_max_brightness: float = 210.0
    capture_min_contrast: float = 25.0
    capture_min_sharpness: float = 40.0  # on the mouth crop resized to 256 px wide
    capture_min_roi_px: int = 140        # mouth crop width in full-resolution pixels
    max_capture_attempts: int = 3        # after this many rejected photos, offer staff help

    # breathing (all values are proposals; the clinical team must approve cycle definition, pace and count)
    breath_cycles: int = 3
    breath_in_s: float = 4.0
    breath_out_s: float = 6.0
    breath_prep_s: float = 4.0
    breath_tolerance: int = 2           # camera count may differ from guided count by this much and still be 'verified'
    breath_max_attempts: int = 2        # after this many tries the result is saved flagged 'not verified'
    breath_min_amp: float = 0.5         # smallest chest-movement swing (analysis pixels) treated as a real signal
    breath_ref_weight: float = 0.6      # how much head movement is subtracted from chest movement
    breath_pause_after_s: float = 2.0
    breathing_finger_step: bool = False # turn on when the pulse oximeter is installed at the chair
    shoulder_min_width: float = 0.22    # shoulder width as a fraction of frame width
    shoulder_max_width: float = 0.70
    body_max_motion: float = 0.25

    # eye examination (all proposals; the clinical team must define positions, durations and the optics)
    eye_face_min_width: float = 0.16     # patient sits closer than for the camera check
    eye_face_max_width: float = 0.60
    eye_yaw_range: tuple = (0.30, 0.70)  # head must stay facing the screen; the EYES move
    eye_open_min: float = 0.12           # lid gap / eye width below this counts as closed (blink)
    eye_calib_points: tuple = ((0.5, 0.5), (0.12, 0.15), (0.5, 0.15), (0.88, 0.15), (0.12, 0.5),
                               (0.88, 0.5), (0.12, 0.85), (0.5, 0.85), (0.88, 0.85))
    eye_calib_settle_s: float = 0.8
    eye_calib_collect_s: float = 1.0
    eye_calib_max_error: float = 0.28    # mean calibration error (fraction of screen) above this = poor
    eye_calib_max_attempts: int = 2
    eye_gaze_tol: float = 0.30           # how far (fraction of screen) the gaze may be from the target
    eye_fix_std: float = 0.10            # how steady the gaze must be
    eye_hold_s: float = 1.2
    eye_grace_s: float = 2.0             # time allowed to move the eyes before corrections are spoken
    eye_max_motion: float = 0.20         # head movement allowed during the eye exam (looser than elsewhere)
    eye_min_contrast: float = 8.0        # a small eye crop is mostly skin, so it has little contrast
    eye_min_sharpness: float = 25.0
    eye_forgive_s: float = 0.8           # brief blinks or jitter do not restart the hold timer
    eye_timeout_s: float = 20.0          # after this long on a gaze step the picture is taken anyway and flagged
    skip_after_s: float = 12.0           # the Skip button appears after this long on one step
    eye_min_roi_both_px: int = 200
    eye_min_roi_single_px: int = 90
    eye_positions: tuple = (("left", (0.12, 0.5)), ("right", (0.88, 0.5)), ("up", (0.5, 0.15)), ("down", (0.5, 0.85)))

    # ECG electrode placement (PROPOSAL: colours, sites and recording time must be approved by the clinical team;
    # colours must be tuned to the real electrodes with scripts/ecg_colour_tool.py)
    # site = a circle anchored on a body landmark: anchor (pose landmark), dx/dy in shoulder widths (x right, y down in the
    # camera picture), radius in shoulder widths.  Pose landmark 12 = patient's right shoulder, 11 = left shoulder.
    _RED_HSV = (((0, 130, 70), (10, 255, 255)), ((170, 130, 70), (179, 255, 255)))
    _YELLOW_HSV = (((20, 110, 100), (35, 255, 255)),)
    _GREEN_HSV = (((36, 80, 45), (98, 255, 255)),)   # covers pure green and teal/cyan-green medical ECG tabs

    ecg_electrodes: tuple = (
        {"name": "RA", "colour": "red", "site_text": "your right shoulder",
         "hsv": _RED_HSV, "anchor": 12, "dx": 0.0, "dy": 0.30, "radius": 0.45},
        {"name": "LA", "colour": "yellow", "site_text": "your left shoulder",
         "hsv": _YELLOW_HSV, "anchor": 11, "dx": 0.0, "dy": 0.30, "radius": 0.45},
        {"name": "LL", "colour": "green", "site_text": "the lower left side of your chest",
         "hsv": _GREEN_HSV, "anchor": 11, "dx": -0.10, "dy": 1.15, "radius": 0.50},
    )
    ecg_limb_electrodes: tuple = (
        {"name": "RA", "colour": "red", "site_text": "your right wrist or forearm",
         "missing_text": "I cannot see your right wrist. Please hold your right wrist or forearm in front of the camera.",
         "hsv": _RED_HSV, "anchor": 16, "anchor_b": 14, "lerp": 0.20, "dx": 0.0, "dy": 0.0, "radius": 0.45},
        {"name": "LA", "colour": "yellow", "site_text": "your left wrist or forearm",
         "missing_text": "I cannot see your left wrist. Please hold your left wrist or forearm in front of the camera.",
         "hsv": _YELLOW_HSV, "anchor": 15, "anchor_b": 13, "lerp": 0.20, "dx": 0.0, "dy": 0.0, "radius": 0.45},
        {"name": "LL", "colour": "green", "site_text": "your left ankle or lower leg",
         "missing_text": "I cannot see your left ankle. Please show your left ankle or lower leg to the camera.",
         "hsv": _GREEN_HSV, "anchor": 27, "anchor_b": 25, "lerp": 0.15, "dx": 0.0, "dy": 0.0, "radius": 0.45},
    )
    ecg_min_area_px: int = 60            # smallest colour blob counted as an electrode (on the 640-px-wide analysis frame)
    ecg_pick_hold_s: float = 1.0
    ecg_hold_s: float = 1.5
    ecg_ankle_wait_s: float = 6.0        # instruction + animated guide wait time for left ankle (no camera validation)
    ecg_record_s: float = 10.0
    ecg_limb_wait_s: float = 5.0
    use_simulated_ecg: bool = False      # TESTING ONLY: makes a fake, clearly labelled ECG so the saved format can be seen

    # workflow
    settle_s: float = 0.8             # "DETECTING" window at the start of each step
    reprompt_s: float = 7.0           # repeat a correction if nothing changes
    assist_after_s: float = 30.0      # offer staff assistance after this long on one step


CONFIG = Config()
