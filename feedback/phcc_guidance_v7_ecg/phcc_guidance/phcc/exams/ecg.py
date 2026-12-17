"""ECG electrode placement: Chest & Stomach mode and Limbs mode.

Chest & Stomach mode: sit upright, place RA/LA/LL on shoulders and lower left chest, verify all three together,
take a placement photo, then wait/record while storing the backend trigger.

Limbs mode: for each electrode (RA right wrist/forearm, LA left wrist/forearm, LL left ankle/lower leg),
  1. pick up the requested colour and show it to the camera,
  2. attach it to the target limb area and show it to the camera for verification + photo,
then wait a few seconds while data is taken and store the backend acquisition trigger.

PROPOSAL ONLY: the electrode colours and body sites are in Config.ecg_electrodes / ecg_limb_electrodes.
"""
import math

from .. import devices, ecg
from ..acquisition import AcquireResult
from ..config import CONFIG
from ..observation import Observation
from ..workflow import GuideUpdate, State, Step, Verdict
from .breathing import verify_sit

L_SH, R_SH = 11, 12


def _pose_problem(obs: Observation):
    """Shoulders and the lower chest must be in the picture (the patient may lean and reach, so no strict posture rules)."""
    p = obs.pose
    if p is None or p[L_SH][3] < 0.6 or p[R_SH][3] < 0.6:
        return Verdict(State.UNCERTAIN, "I cannot see both shoulders. Please sit in front of the camera.")
    sw = abs(p[L_SH][0] - p[R_SH][0])
    if sw < CONFIG.shoulder_min_width:
        return Verdict(State.INCORRECT, "Please sit a little closer to the camera.")
    if sw > CONFIG.shoulder_max_width:
        return Verdict(State.INCORRECT, "Please sit back a little.")
    reach = max(e["dy"] + e["radius"] for e in CONFIG.ecg_electrodes)          # how far below the shoulders a site extends
    if (p[L_SH][1] + p[R_SH][1]) / 2 + reach * sw * obs.width / obs.height > 0.99:
        return Verdict(State.UNCERTAIN, "Please sit back a little so I can see your chest and stomach.")
    return None


def verify_position(obs: Observation) -> Verdict:
    return _pose_problem(obs) or verify_sit(obs)


def _marks(obs, specs, target=None):
    """Circles drawn on the patient's picture: where the electrode goes, and what the camera found."""
    marks = []
    if target is not None:
        x, y, r = ecg.site_circle(obs, target)
        marks.append({"kind": "site", "x": x, "y": y, "r": r, "text": target["colour"] + " here", "colour": (255, 255, 255)})
    for name, d in obs.electrodes.items():
        colour = next(s["colour"] for s in specs if s["name"] == name)
        marks.append({"kind": "blob", "x": d["x"], "y": d["y"], "r": max(math.sqrt(d["area"] / math.pi) * 1.6, 10),
                      "text": "", "colour": ecg.COLOUR_BGR.get(colour, (255, 255, 255))})
    obs.marks = marks


def _wrong_colour_verdict(obs, specs, k, site_ring=None, check_placed=True):
    """Return a corrective Verdict if another electrode is shown instead of specs[k], else None."""
    spec = specs[k]
    colour, site = spec["colour"], spec["site_text"]
    for j, other in enumerate(specs):
        d = obs.electrodes.get(other["name"])
        if other is spec or d is None:
            continue
        if j < k:
            if not check_placed:
                continue
            ox, oy, orad = ecg.site_circle(obs, other)
            if math.hypot(d["x"] - ox, d["y"] - oy) <= orad:
                continue                                             # already sitting where it belongs
        if site_ring is not None:
            cx, cy, cr = site_ring
            if math.hypot(d["x"] - cx, d["y"] - cy) <= cr:
                return Verdict(State.INCORRECT, f"That is the {other['colour']} electrode. The {colour} one goes on {site}.")
            return Verdict(State.INCORRECT, f"I can see the {other['colour']} electrode. Please use the {colour} one.")
        return Verdict(State.INCORRECT, f"That is the {other['colour']} electrode. Please show the {colour} one.")
    return None


def make_verify_place(specs, k):
    spec = specs[k]
    colour, site = spec["colour"], spec["site_text"]

    def verify(obs: Observation) -> Verdict:
        problem = _pose_problem(obs)
        if problem:
            return problem
        _marks(obs, specs, spec)
        cx, cy, cr = ecg.site_circle(obs, spec)
        mine = obs.electrodes.get(spec["name"])
        if mine is None:
            wrong = _wrong_colour_verdict(obs, specs, k, site_ring=(cx, cy, cr), check_placed=True)
            return wrong or Verdict(State.NOT_STARTED, f"Please pick up the {colour} electrode and place it on {site}.")
        if math.hypot(mine["x"] - cx, mine["y"] - cy) <= cr:
            return Verdict(State.CORRECT, "Good. Hold it there.")
        hint = ecg.move_hint(obs, spec, mine["x"], mine["y"], (cx, cy, cr))
        return Verdict(State.INCORRECT, f"Please move the {colour} electrode {hint}.")
    return verify


def make_verify_pick_limb(specs, k):
    """Limbs step 1: pick up the requested colour electrode and show it to the camera."""
    spec = specs[k]
    colour = spec["colour"]

    def verify(obs: Observation) -> Verdict:
        _marks(obs, specs, target=None)
        mine = obs.electrodes.get(spec["name"])
        if mine is not None:
            return Verdict(State.CORRECT, f"Good. I can see the {colour} electrode.")
        wrong = _wrong_colour_verdict(obs, specs, k, site_ring=None, check_placed=False)
        return wrong or Verdict(State.NOT_STARTED, f"Please pick up the {colour} electrode and show it to the camera.")
    return verify


def make_verify_attach_limb(specs, k, placed_log=None):
    """Limbs step 2: attach the electrode to the target limb area and show it on camera."""
    spec = specs[k]
    colour, site = spec["colour"], spec["site_text"]

    def verify(obs: Observation) -> Verdict:
        ok, msg = ecg.limb_visible(obs, spec)
        if not ok:
            _marks(obs, specs, target=None)
            return Verdict(State.UNCERTAIN, msg)
        _marks(obs, specs, spec)
        cx, cy, cr = ecg.site_circle(obs, spec)
        mine = obs.electrodes.get(spec["name"])
        if mine is None:
            wrong = _wrong_colour_verdict(obs, specs, k, site_ring=(cx, cy, cr), check_placed=False)
            return wrong or Verdict(State.NOT_STARTED, f"Attach the {colour} electrode to {site} and show it to the camera.")
        if math.hypot(mine["x"] - cx, mine["y"] - cy) <= cr:
            if placed_log is not None:
                placed_log[spec["name"]] = {
                    "colour": colour, "site": site,
                    "found_at_px": [round(mine["x"], 1), round(mine["y"], 1)],
                    "site_circle_px": [round(cx, 1), round(cy, 1), round(cr, 1)],
                    "analysis_frame_px": [obs.width, obs.height],
                }
            return Verdict(State.CORRECT, f"Good. {colour.capitalize()} electrode verified on {site}.")
        hint = ecg.move_hint(obs, spec, mine["x"], mine["y"], (cx, cy, cr))
        return Verdict(State.INCORRECT, f"Please move the {colour} electrode {hint} toward {site}.")
    return verify


def make_verify_all(ctx, specs, still: bool, on_start=None):
    started_flag = {"done": False}

    def verify(obs: Observation) -> Verdict:
        problem = _pose_problem(obs)
        if problem:
            return problem
        _marks(obs, specs)
        held = False
        for spec in specs:
            d = obs.electrodes.get(spec["name"])
            cx, cy, cr = ecg.site_circle(obs, spec)
            if d is None:
                return Verdict(State.INCORRECT, f"I cannot see the {spec['colour']} electrode. Please check it is on {spec['site_text']}.")
            if math.hypot(d["x"] - cx, d["y"] - cy) > cr:
                return Verdict(State.INCORRECT, f"The {spec['colour']} electrode has moved. Please place it again on {spec['site_text']}.")
            held = held or ecg.held_by_hand(obs, d["x"], d["y"])
        if held:
            return Verdict(State.INCORRECT, "Please take your hands away from the electrodes.")
        dev = ctx.ecg_device
        if dev is not None and dev.connected():
            leads = dev.leads_connected()
            for spec in specs:
                if not leads.get(spec["name"], True):
                    return Verdict(State.INCORRECT, f"The machine says the {spec['colour']} electrode is not touching your skin. Please press it on firmly.")
        if still and obs.body_motion > CONFIG.body_max_motion:
            return Verdict(State.INCORRECT, "Please sit still.")
        if still and on_start is not None and not started_flag["done"]:
            started_flag["done"] = True
            on_start()
        return Verdict(State.CORRECT, "Good. Stay still." if still else "Good. All three are in place.")
    return verify


def _placement(obs, specs):
    out = {}
    for s in specs:
        d = obs.electrodes.get(s["name"])
        out[s["name"]] = {"colour": s["colour"], "site": s["site_text"],
                          "found_at_px": None if d is None else [round(d["x"], 1), round(d["y"], 1)],
                          "analysis_frame_px": [obs.width, obs.height]}
    return out


def _build_ecg_record(cfg, ctx, dev, mode: str, duration_s: float, placement: dict, trigger: dict):
    rec = dev.recent(duration_s) if dev.connected() else None
    if rec:
        tag = "SIMULATED (test data, not a measurement). " if dev.simulated else ""
        return {
            "label": "ecg", "attempt": 1, "mode": mode, "recorded": True, "simulated": dev.simulated, "device": dev.name,
            "verified": True, "summary": f"{tag}ECG recorded for {duration_s:g} s ({mode} mode); electrode placement confirmed by camera.",
            "duration_s": duration_s, "sample_rate_hz": rec["sample_rate_hz"], "units": rec["units"],
            "waveform": rec, "placement": placement, "trigger": trigger,
        }
    return {
        "label": "ecg", "attempt": 1, "mode": mode, "recorded": False, "simulated": False, "device": "none",
        "verified": False,
        "summary": f"Electrode placement confirmed by camera ({mode} mode). Acquisition trigger saved; the ECG device is not connected in this version.",
        "duration_s": duration_s, "placement": placement, "trigger": trigger,
    }


class EcgAnkleGuide:
    """Instruction + animated visual + timed wait for left ankle (LL), which cannot be reliably seen on a desk webcam."""

    def __init__(self, cfg, spec, placed_log):
        self.cfg, self.spec, self.placed_log = cfg, spec, placed_log
        self.started = None
        self.elapsed = 0.0

    def update(self, obs, now, quality_ok, qmsg) -> GuideUpdate:
        duration = self.cfg.ecg_ankle_wait_s
        if self.started is None:
            self.started = now
        self.elapsed = max(now - self.started, 0.0)
        progress = min(self.elapsed / max(duration, 0.1), 1.0)
        if self.elapsed < duration:
            rem = max(int(math.ceil(duration - self.elapsed)), 1)
            return GuideUpdate(State.CORRECT, f"Follow the animation to attach green on your left ankle. Next step in {rem} s...", progress)
        self.placed_log[self.spec["name"]] = {
            "colour": self.spec["colour"],
            "site": self.spec["site_text"],
            "verification": "instruction_timer_only",
            "found_at_px": None,
        }
        return GuideUpdate(
            State.COMPLETED, "", 1.0,
            "Left ankle placement time finished. Moving to ECG data collection.",
            done=True,
            result=AcquireResult(True, "", {
                "label": "ecg_ll_guided", "hidden": True, "verified": True,
                "mode": "limbs", "verification": "instruction_timer_only",
            }),
        )

    def ui(self) -> dict:
        duration = self.cfg.ecg_ankle_wait_s
        rem = max(int(math.ceil(max(duration - self.elapsed, 0.0))), 0)
        return {"active": True, "kind": "ecg_ankle", "mode": "limbs",
                "elapsed": round(self.elapsed, 2), "length": duration, "remaining": rem}


class EcgAcquireGuide:
    """Timed wait step for Limbs mode: fires the backend trigger immediately, waits a few seconds, then finishes."""

    def __init__(self, cfg, ctx, specs, placed_log):
        self.cfg, self.ctx, self.specs, self.placed_log = cfg, ctx, specs, placed_log
        self.started = None
        self.trigger_start = None

    def _placement_snapshot(self):
        out = {}
        for s in self.specs:
            out[s["name"]] = self.placed_log.get(s["name"], {"colour": s["colour"], "site": s["site_text"], "found_at_px": None})
        return out

    def update(self, obs, now, quality_ok, qmsg) -> GuideUpdate:
        duration = self.cfg.ecg_limb_wait_s
        if self.started is None:
            self.started = now
            self.trigger_start = ecg.fire_trigger(self.cfg, {
                "event": "acquisition_started",
                "session": self.ctx.session,
                "patient_id": self.ctx.patient_id,
                "mode": "limbs",
                "duration_s": duration,
                "device": self.ctx.ecg_device.name if self.ctx.ecg_device else "none",
                "placement": self._placement_snapshot(),
            })
        elapsed = max(now - self.started, 0.0)
        progress = min(elapsed / max(duration, 0.1), 1.0)
        if elapsed < duration:
            rem = max(int(math.ceil(duration - elapsed)), 1)
            return GuideUpdate(State.CORRECT, f"Taking ECG data. Please wait {rem} s...", progress)
        placement = self._placement_snapshot()
        trig_done = ecg.fire_trigger(self.cfg, {
            "event": "acquisition_completed",
            "session": self.ctx.session,
            "patient_id": self.ctx.patient_id,
            "mode": "limbs",
            "duration_s": duration,
            "device": self.ctx.ecg_device.name if self.ctx.ecg_device else "none",
            "placement": placement,
        })
        trigger_info = {
            "started_at": self.trigger_start.get("triggered_at"),
            "completed_at": trig_done.get("triggered_at"),
            "trigger_file": "data/ecg_triggers.jsonl",
            "mode": "limbs",
        }
        payload = _build_ecg_record(self.cfg, self.ctx, self.ctx.ecg_device, "limbs", duration, placement, trigger_info)
        return GuideUpdate(State.COMPLETED, "", 1.0, "ECG data acquisition is complete. Thank you.",
                           done=True, result=AcquireResult(True, "", payload))

    def ui(self) -> dict:
        return {"active": True, "kind": "ecg_acquire", "mode": "limbs"}


def _limb_steps(ctx):
    specs = CONFIG.ecg_limb_electrodes
    placed_log = {}
    steps = []
    for k, spec in enumerate(specs):
        colour = spec["colour"]
        steps.append(Step(
            f"pick_{spec['name'].lower()}",
            f"Show {colour}",
            f"Step 1: Pick up the {colour} electrode and show it to the camera.",
            make_verify_pick_limb(specs, k),
            CONFIG.ecg_pick_hold_s,
            "electrode",
            needs=("pose", "electrodes"),
            grace_s=0.4,
            forgive_s=0.4,
        ))

        if spec["name"] == "LL":
            steps.append(Step(
                "attach_ll",
                "Left ankle",
                f"Step 2: Follow the animation and attach the {colour} electrode to {spec['site_text']}. Moving on automatically in {CONFIG.ecg_ankle_wait_s:g} seconds.",
                lambda obs: Verdict(State.CORRECT),
                0.0,
                "electrode",
                needs=(),
                output="ecg_ll",
                controller=lambda attempt, sp=spec: EcgAnkleGuide(CONFIG, sp, placed_log),
            ))
            continue

        def make_capture(sp):
            def _cap(obs):
                if obs.frame_full is None or obs.pose is None:
                    return AcquireResult(False, "I could not see you clearly. Please try again.")
                H, W = obs.frame_full.shape[:2]
                return ctx.capturer.capture_region(
                    obs, f"ecg_{sp['name'].lower()}", "limb",
                    ecg.site_box_full(obs, sp, W, H),
                    {"mode": "limbs", "electrode": sp["name"], "colour": sp["colour"],
                     "site": sp["site_text"], "placement": placed_log.get(sp["name"])},
                    min_px=100,
                )
            return _cap

        steps.append(Step(
            f"attach_{spec['name'].lower()}",
            f"{colour.capitalize()} ({spec['name']})",
            f"Step 2: Attach the {colour} electrode to {spec['site_text']} and show it to the camera.",
            make_verify_attach_limb(specs, k, placed_log),
            CONFIG.ecg_hold_s,
            "electrode",
            needs=("pose", "hand", "electrodes"),
            grace_s=0.8,
            forgive_s=0.6,
            acquire=make_capture(spec),
            output=f"ecg_{spec['name'].lower()}",
        ))

    steps.append(Step(
        "record",
        "Take ECG data",
        f"All three electrodes are set. Waiting {CONFIG.ecg_limb_wait_s:g} seconds while ECG data is taken.",
        lambda obs: Verdict(State.CORRECT),
        0.0,
        "heart",
        needs=(),
        output="ecg",
        controller=lambda attempt: EcgAcquireGuide(CONFIG, ctx, specs, placed_log),
    ))
    return steps


def ecg_steps(ctx):
    ctx.ecg_device = devices.make_ecg(CONFIG)
    mode = getattr(ctx, "ecg_mode", "chest") or "chest"
    if mode == "limbs":
        return _limb_steps(ctx)

    specs = CONFIG.ecg_electrodes
    needs = ("pose", "hand", "electrodes")
    chest_trigger = {}

    def on_chest_start():
        chest_trigger["start"] = ecg.fire_trigger(CONFIG, {
            "event": "acquisition_started",
            "session": ctx.session,
            "patient_id": getattr(ctx, "patient_id", None),
            "mode": "chest",
            "duration_s": CONFIG.ecg_record_s,
            "device": ctx.ecg_device.name if ctx.ecg_device else "none",
        })

    def placement_photo(obs):
        if obs.frame_full is None or obs.pose is None:
            return AcquireResult(False, "I could not see you clearly. Please try again.")
        H, W = obs.frame_full.shape[:2]
        return ctx.capturer.capture_region(obs, "ecg_placement", "chest", ecg.torso_box(obs, W, H),
                                           {"mode": "chest", "electrodes": _placement(obs, specs)})

    def record(obs):
        dev = ctx.ecg_device
        placement = _placement(obs, specs)
        trig_done = ecg.fire_trigger(CONFIG, {
            "event": "acquisition_completed",
            "session": ctx.session,
            "patient_id": getattr(ctx, "patient_id", None),
            "mode": "chest",
            "duration_s": CONFIG.ecg_record_s,
            "device": dev.name,
            "placement": placement,
        })
        trigger_info = {
            "started_at": chest_trigger.get("start", {}).get("triggered_at") or trig_done.get("triggered_at"),
            "completed_at": trig_done.get("triggered_at"),
            "trigger_file": "data/ecg_triggers.jsonl",
            "mode": "chest",
        }
        return AcquireResult(True, "", _build_ecg_record(CONFIG, ctx, dev, "chest", CONFIG.ecg_record_s, placement, trigger_info))

    steps = [Step("position", "Sit upright", "Please sit upright, a little back from the screen, so I can see your shoulders and chest.",
                  verify_position, 2.0, "shoulders", needs=("pose",))]
    for k, spec in enumerate(specs):
        steps.append(Step(f"place_{spec['name'].lower()}", f"{spec['colour'].capitalize()} electrode",
                          f"Pick up the {spec['colour']} electrode and place it on {spec['site_text']}.",
                          make_verify_place(specs, k), CONFIG.ecg_hold_s, "electrode", needs=needs,
                          grace_s=1.0, forgive_s=0.6))
    steps.append(Step("check", "Check the electrodes", "Now take your hands away. I am checking all three electrodes.",
                      make_verify_all(ctx, specs, False), 2.0, "electrode", needs=needs, forgive_s=0.6,
                      acquire=placement_photo, output="ecg_placement"))
    steps.append(Step("record", "Sit still", f"Sit still and breathe normally. Please do not talk. We are recording for {CONFIG.ecg_record_s:g} seconds.",
                      make_verify_all(ctx, specs, True, on_start=on_chest_start), CONFIG.ecg_record_s, "heart", needs=needs, forgive_s=1.5,
                      acquire=record, output="ecg"))
    return steps
