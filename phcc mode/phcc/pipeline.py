"""Two threads so the video stays smooth while the AI runs at its own pace:
  capture thread  : camera -> (latest small frame) + JPEG for the browser, overlay from the latest result
  analysis thread : latest small frame -> quality -> only the landmarkers the current step needs -> workflow
"""
import json
import os
import threading
import time

import cv2

from . import camera, ecg, eye, oral, quality, results, supabase_upload
from .acquisition import Capturer
from .coaching import BodyTracker, FaceTracker
from .context import ExamContext
from .notify import AssistNotifier
from .config import CONFIG, ROOT
from .exams import EXAMS, TRIAGE_OPTIONS
from .observation import Observation
from .storage import Store
from .vision import Landmarkers, draw_guides, draw_overlay
from .workflow import Workflow


class Pipeline:
    def __init__(self, cfg=CONFIG):
        self.cfg = cfg
        self.store = Store(cfg.db_path)
        self.notifier = AssistNotifier(cfg)
        self.tracker = FaceTracker(cfg)
        self.body = BodyTracker(cfg)
        self.gaze = eye.GazeTracker(cfg)
        self.ctx = None
        self.patient_id = None
        self.triage_reason = None
        self.interview_id = None
        self.ecg_mode = "chest"
        self._finalized = {}
        self._final_lock = threading.Lock()
        self.workflow = None
        self.overlay = False
        self.error = None
        self._lock = threading.Lock()
        self._jpeg = b""
        self._small = None          # latest downscaled frame for analysis
        self._full = None           # matching full-resolution frame (used for saved photos)
        self._small_seq = 0
        self._obs = Observation()
        self._dev = {"fps": 0.0, "infer_fps": 0.0, "infer_ms": 0.0, "quality": {},
                     "faces": 0, "hands": 0, "pose": False, "models": [],
                     "face": {}}
        self._running = False
        self._threads = []

    # ---- lifecycle -----------------------------------------------------------------------
    def start(self):
        self._running = True
        self._threads = [threading.Thread(target=self._capture_loop, daemon=True),
                         threading.Thread(target=self._analysis_loop, daemon=True)]
        for t in self._threads:
            t.start()

    def stop(self):
        self._running = False
        for t in self._threads:
            t.join(timeout=3)

    # ---- exam control --------------------------------------------------------------------
    def _on_event(self, kind: str, payload: dict):
        self.store.log(kind, payload)
        if kind == "assist_requested":
            self.notifier.trigger({"session": self.store.session, **payload})

    def start_exam(self, exam_id: str, consent: bool = False, patient_id: str = None, mode: str = None, reason: str = None, interview_id: str = None):
        spec = EXAMS[exam_id]
        if mode in ("chest", "limbs"):
            self.ecg_mode = mode
        session = self.store.new_session()
        self.patient_id = (patient_id or "").strip()[:64] or None
        if reason is not None:
            self.triage_reason = (reason or "").strip()[:64] or None
        if interview_id is not None:
            self.interview_id = (interview_id or "").strip()[:64] or None
        if consent:
            self.store.log("consent_given", {"exam": exam_id, "mode": self.ecg_mode if exam_id == "ecg" else None,
                                              "reason": self.triage_reason, "interview_id": self.interview_id})
        self.tracker.reset()
        self.body.reset()
        ctx = ExamContext(self.cfg, session, Capturer(self.cfg, session),
                          ecg_mode=self.ecg_mode, patient_id=self.patient_id,
                          triage_reason=self.triage_reason, interview_id=self.interview_id)
        self.ctx = ctx
        self.gaze.reset()
        self.workflow = Workflow(exam_id, spec["title"], spec["build"](ctx), self.cfg,
                                 on_event=self._on_event)
        self.workflow.start()

    def switch_ecg_mode(self, mode: str):
        if mode not in ("chest", "limbs"):
            raise ValueError("Invalid ECG mode")
        self.ecg_mode = mode
        if self.workflow and self.workflow.exam_id == "ecg" and self.workflow.status == "running":
            self.start_exam("ecg", consent=True, patient_id=self.patient_id, mode=mode)
        return self.ecg_mode

    def acknowledge_assist(self, req_id: int):
        req = self.notifier.acknowledge(req_id)
        if req and self.workflow and req.get("session") == self.store.session:
            self.workflow.acknowledge_assist()
        return req

    def finalize(self):
        """Write the result package once per session (safe to call repeatedly)."""
        wf, ctx = self.workflow, self.ctx
        if wf is None or ctx is None or wf.status not in ("completed", "ended", "stopped"):
            return None
        with self._final_lock:
            if ctx.session in self._finalized:
                return self._finalized[ctx.session]
            try:
                res = results.finalize(wf, ctx, self.store, list(self.notifier.requests.values()), self.cfg, self.patient_id)
                folder = self.cfg.capture_dir / ctx.session
                info = {"status": res["status"], "folder": os.path.relpath(folder, ROOT),
                        "result_json": os.path.relpath(folder / "result.json", ROOT), "flags": res["flags"]}
            except Exception as e:   # never lose the patient's session because of a saving problem
                info = {"status": "error", "error": str(e)}
                print(f"[RESULTS] could not save: {e}")
            self._finalized[ctx.session] = info
            self.store.log("results_saved", info)
            if info.get("status") != "error" and self.cfg.supabase_auto_upload:
                self._start_supabase_upload(ctx.session, res, folder, info)
            return info

    def _start_supabase_upload(self, session_id: str, result_doc: dict, folder, info: dict):
        candidates = supabase_upload.select_upload_candidates(result_doc, folder)
        if not candidates:
            info["supabase"] = {"status": "no_eligible_images", "uploads": [], "errors": []}
            return
        ok, msg = supabase_upload.is_configured(self.cfg)
        if not ok:
            info["supabase"] = {"status": "skipped", "reason": msg, "uploads": [], "errors": []}
            return
        info["supabase"] = {"status": "uploading", "uploads": [], "errors": []}

        def _worker():
            up = supabase_upload.upload_session_results(result_doc, folder, self.cfg)
            with self._final_lock:
                if session_id in self._finalized:
                    self._finalized[session_id]["supabase"] = up
            try:
                rpath = folder / "result.json"
                if rpath.exists():
                    doc = json.loads(rpath.read_text(encoding="utf-8"))
                    doc["supabase_uploads"] = up
                    rpath.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
            except Exception as e:
                print(f"[SUPABASE] could not update result.json: {e}")
            self.store.log("supabase_upload", up)

        threading.Thread(target=_worker, daemon=True).start()

    def finish_exam(self):
        """'End and save': stop now and keep everything captured so far."""
        if self.workflow and self.workflow.status == "running":
            self.workflow.end_early()
        return self.finalize()

    def skip_step(self):
        if self.workflow and self.workflow.status == "running":
            self.workflow.skip_step()

    def end_exam(self):
        """Leave the examination screen. Anything captured is saved first."""
        if self.workflow and self.workflow.status == "running":
            self.workflow.end_early("stopped")
        self.finalize()
        self.workflow = None

    # ---- outputs -------------------------------------------------------------------------
    def jpeg(self) -> bytes:
        with self._lock:
            return self._jpeg

    def snapshot(self) -> dict:
        with self._lock:
            dev = dict(self._dev)
        wf = self.workflow.snapshot() if self.workflow else {"status": "idle"}
        saved = self._finalized.get(self.ctx.session) if (self.workflow and self.ctx) else None
        return {"workflow": wf, "saved": saved, "dev": dev, "error": self.error, "overlay": self.overlay,
                "ecg_mode": self.ecg_mode,
                "triage_options": TRIAGE_OPTIONS,
                "exams": [{"id": k, "title": v["title"], "blurb": v["blurb"]} for k, v in EXAMS.items()]}

    # ---- capture thread ------------------------------------------------------------------
    def _open_camera(self):
        return camera.open_camera(self.cfg)

    def _capture_loop(self):
        cap = self._open_camera()
        if not cap.isOpened():
            target = self.cfg.camera_name or f"index {self.cfg.camera_index}"
            self.error = f"Could not open the camera ({target}). Check it is connected, close other apps that use it, and restart."
            return
        fps, last = 0.0, time.perf_counter()
        while self._running:
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.02)
                continue
            scale = self.cfg.process_width / frame.shape[1]
            small = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            with self._lock:
                self._small, self._full, self._small_seq = small, frame, self._small_seq + 1
                obs = self._obs

            view = draw_overlay(small.copy(), obs) if self.overlay else small
            view = cv2.flip(view, 1)   # mirror so the patient sees themselves as in a mirror
            view = draw_guides(view, obs)
            ok, buf = cv2.imencode(".jpg", view, [cv2.IMWRITE_JPEG_QUALITY, 80])

            now = time.perf_counter()
            fps = 0.9 * fps + 0.1 * (1.0 / max(now - last, 1e-6))
            last = now
            with self._lock:
                if ok:
                    self._jpeg = buf.tobytes()
                self._dev["fps"] = round(fps, 1)
        cap.release()

    # ---- analysis thread -----------------------------------------------------------------
    def _analysis_loop(self):
        try:
            models = Landmarkers(self.cfg.model_dir)
        except Exception as e:  # missing models etc.
            self.error = str(e)
            return
        q_smooth, seen, ifps, last = {}, -1, 0.0, time.perf_counter()
        while self._running:
            with self._lock:
                small, full, seq = self._small, self._full, self._small_seq
            if small is None or seq == seen:
                time.sleep(0.005)
                continue
            seen = seq

            q = quality.assess(small)
            q_smooth = q if not q_smooth else {k: 0.7 * q_smooth[k] + 0.3 * q[k] for k in q}

            wf = self.workflow
            running = bool(wf and wf.status == "running")
            needs = wf.needs if running else (("face", "hand", "pose") if self.overlay else ())

            t0 = time.perf_counter()
            obs = models.process(small, q_smooth, needs)
            obs.frame, obs.frame_full = small, full
            if "face" in needs:
                self.tracker.update(obs)
                if obs.face is not None:
                    eye.compute_features(obs)
                    self.gaze.update(obs, self.ctx.gaze if self.ctx else None)
                    obs.mouth_open = oral.open_ratio(obs.face)
                    obs.tongue_fraction = oral.tongue_fraction(small, obs.face, self.cfg.tongue_delta_a)
            else:
                self.tracker.reset()
            if "electrodes" in needs:
                specs = self.cfg.ecg_limb_electrodes if self.ecg_mode == "limbs" else self.cfg.ecg_electrodes
                obs.electrodes = ecg.detect_electrodes(small, specs, self.cfg.ecg_min_area_px,
                                                       ecg.head_circle(obs) if obs.pose is not None else None)
            if "pose" in needs:
                self.body.update(obs)
            else:
                self.body.reset()
            infer_ms = (time.perf_counter() - t0) * 1000
            if running:
                wf.update(obs)
                if wf.status == "completed":
                    self.finalize()
            breath = wf.ctrl.dev() if (running and wf.ctrl is not None and hasattr(wf.ctrl, "dev")) else {}

            now = time.perf_counter()
            ifps = 0.9 * ifps + 0.1 * (1.0 / max(now - last, 1e-6))
            last = now
            with self._lock:
                self._obs = obs
                self._dev["breath"] = breath
                self._dev["ecg"] = {n: int(d["area"]) for n, d in obs.electrodes.items()}
                est = self.ctx.gaze if self.ctx else None
                self._dev["eye"] = ({"gaze": [round(x, 3) for x in obs.gaze] if obs.gaze else None,
                                     "open": round(obs.eye_open, 3), "yaw": round(obs.head_yaw, 3),
                                     "disp": round(obs.gaze_disp, 3), "usable": bool(est and est.usable),
                                     "calib_err": round(est.error, 3) if est.error is not None else None}
                                    if est is not None else {})
                self._dev.update({"infer_fps": round(ifps, 1), "infer_ms": round(infer_ms, 1),
                                  "quality": {k: round(v, 1) for k, v in q_smooth.items()},
                                  "faces": int(obs.face is not None), "hands": len(obs.hands),
                                  "pose": obs.pose is not None, "models": list(needs),
                                  "face": {"width": round(obs.face_width, 3), "trend": obs.distance_trend,
                                           "open": round(obs.mouth_open, 3),
                                           "tongue": round(obs.tongue_fraction, 2),
                                           "motion": round(obs.motion, 3)}})
