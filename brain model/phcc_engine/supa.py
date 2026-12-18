"""Reads model results and images from Supabase. Standard library only. Never prints secrets."""
import json, os, re, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ALIASES = {"burn": "burn_injury", "injury": "burn_injury", "eye": "external_eye"}
MODELS = {"tongue", "skin", "burn_injury", "wound", "retina", "external_eye"}

def load_env(path=".env"):
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)

def parse_ts(text):
    """Handles Supabase forms like 2026-12-17 20:20:20.81138+00 on any Python 3.9+."""
    text = text.strip().replace("Z", "+00:00")
    m = re.match(r"^(.*?)(\.\d+)?([+-]\d\d(?::?\d\d)?)?$", text)
    base, frac, tz = m.group(1), (m.group(2) or ".0")[1:7].ljust(6, "0"), m.group(3) or "+00:00"
    if len(tz) == 3:
        tz += ":00"
    elif len(tz) == 5:
        tz = tz[:3] + ":" + tz[3:]
    return datetime.fromisoformat(f"{base}.{frac}{tz}")

class Client:
    def __init__(self):
        names = ["SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_USER_EMAIL", "SUPABASE_USER_PASSWORD"]
        absent = [n for n in names if not os.environ.get(n)]
        if absent:
            raise RuntimeError("missing in .env: " + ", ".join(absent))
        self.url = os.environ["SUPABASE_URL"].rstrip("/")
        self.key = os.environ["SUPABASE_PUBLISHABLE_KEY"]
        self.bucket = os.environ.get("SUPABASE_BUCKET", "medical-images")
        self.table = os.environ.get("SUPABASE_JOBS_TABLE", "prediction_jobs")
        self.token = None

    def _call(self, path, body=None, token=None):
        headers = {"apikey": self.key}
        if token:
            headers["Authorization"] = "Bearer " + token
        data = None
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url + path, data, headers), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as err:
            try:
                info = json.loads(err.read())
                reason = next((str(info[k]) for k in ("msg", "error_description", "message", "error") if info.get(k)), "")
            except ValueError:
                reason = ""
            err.close()
            raise RuntimeError(f"Supabase answered {err.code} for {path.split('?')[0]}" + (f": {reason}" if reason else "")) from None
        except urllib.error.URLError as err:
            raise RuntimeError(f"cannot reach Supabase ({err.reason})") from None

    def login(self):
        reply = self._call("/auth/v1/token?grant_type=password",
                           {"email": os.environ["SUPABASE_USER_EMAIL"], "password": os.environ["SUPABASE_USER_PASSWORD"]})
        self.token = json.loads(reply)["access_token"]

    def jobs(self):
        path = f"/rest/v1/{urllib.parse.quote(self.table)}?select=*&order=created_at.desc&limit=200"
        return json.loads(self._call(path, token=self.token))

    def download(self, image_path):
        return self._call(f"/storage/v1/object/authenticated/{urllib.parse.quote(self.bucket)}/"
                          f"{urllib.parse.quote(image_path)}", token=self.token)

def parse_scores(job):
    """(scores, partial). 'partial' means only detected labels were stored, not every class."""
    result = job.get("result") or {}
    if isinstance(result, str):
        result = json.loads(result)
    for key in ("probabilities", "scores", "confidences", "probs"):
        if isinstance(result.get(key), dict) and result[key]:
            return {str(k): float(v) for k, v in result[key].items()}, False
    found = result.get("detected")
    if isinstance(found, list) and found:
        labels = [x if isinstance(x, str) else str(x.get("label")) for x in found]
        return {label: float(job.get("confidence") or 100) for label in labels}, True
    return None, False

def extension(path, data):
    suffix = Path(path).suffix.lower()
    if suffix in (".jpg", ".jpeg", ".png", ".webp"):
        return suffix
    return ".png" if data[:4] == b"\x89PNG" else ".webp" if data[8:12] == b"WEBP" else ".jpg"

def _norm_pid(val) -> str:
    return "".join(str(val or "").split()).upper()


def _aadhaar_last4(val) -> str:
    s = _norm_pid(val)
    if len(s) == 12 and s.isdigit():
        return s[-4:]
    if s.startswith("XXXXXXXX") and len(s) == 12 and s[-4:].isdigit():
        return s[-4:]
    return ""


def same_person(a, b) -> bool:
    na, nb = _norm_pid(a), _norm_pid(b)
    if not na or not nb or na == "UNKNOWN" or nb == "UNKNOWN":
        return False
    if na == nb:
        return True
    la, lb = _aadhaar_last4(na), _aadhaar_last4(nb)
    return bool(la and lb and la == lb)


def _job_person_id(job) -> str:
    meta = job.get("metadata") if isinstance(job.get("metadata"), dict) else {}
    return str(job.get("person_id") or meta.get("person_id") or meta.get("patient_id") or "").strip()


def fetch_case(base, hours=48, client=None, cache="images", now=None):
    """Replace base['results'] with the newest completed job per model within the window, filtered to one person."""
    if client is None:
        load_env()
        client = Client()
        client.login()
    now = now or datetime.now(timezone.utc)
    target_pid = str(base.get("patient_id") or "").strip()
    if target_pid.upper() == "UNKNOWN":
        target_pid = ""
    explicit_pid = bool(target_pid)

    jobs = list(client.jobs())
    if not target_pid:
        for job in jobs:
            name = ALIASES.get(str(job.get("input_label") or "").lower(), str(job.get("input_label") or "").lower())
            if name in MODELS and job.get("status") == "completed" and now - parse_ts(job["created_at"]) <= timedelta(hours=hours):
                pid = _job_person_id(job)
                if pid:
                    target_pid = pid
                break

    newest, notes, pending_jobs = {}, [], {}
    for job in jobs:  # newest first
        if target_pid:
            jpid = _job_person_id(job)
            if explicit_pid and (not jpid or not same_person(jpid, target_pid)):
                continue
            if not explicit_pid and jpid and not same_person(jpid, target_pid):
                continue
        name = str(job.get("input_label") or "").lower()
        name = ALIASES.get(name, name)
        if name not in MODELS:
            continue
        if now - parse_ts(job["created_at"]) > timedelta(hours=hours):
            continue
        if job.get("status") == "completed" and name not in newest:
            newest[name] = job
    for job in jobs:
        if target_pid:
            jpid = _job_person_id(job)
            if explicit_pid and (not jpid or not same_person(jpid, target_pid)):
                continue
            if not explicit_pid and jpid and not same_person(jpid, target_pid):
                continue
        name = ALIASES.get(str(job.get("input_label")).lower(), str(job.get("input_label")).lower())
        if name in MODELS and name not in newest and job.get("status") in ("pending", "failed", "error") \
                and now - parse_ts(job["created_at"]) <= timedelta(hours=hours):
            notes.append(f"{name}: latest job is {job['status']}" + (" - " + job["error_message"] if job.get("error_message") else ""))
            if job.get("status") == "pending" and name not in pending_jobs:
                pending_jobs[name] = job
    results = {}
    Path(cache).mkdir(exist_ok=True)
    for name, job in newest.items():
        scores, partial = parse_scores(job)
        if not scores:
            notes.append(f"{name}: completed job has no readable scores")
            continue
        entry = {"scores": scores, "partial": partial,
                 "source": {"model": job.get("model_name"), "job": job["id"],
                            "processed_at": job.get("processed_at"), "created_at": job.get("created_at")}}
        if partial:
            notes.append(f"{name}: only detected labels are stored; their score is the job's overall confidence")
        if job.get("image_path"):
            try:
                data = client.download(job["image_path"])
                file = Path(cache) / (job["id"] + extension(job["image_path"], data))
                file.write_bytes(data)
                entry["image"] = str(file)
            except RuntimeError as err:
                notes.append(f"{name}: image download failed ({err})")
        results[name] = entry
    pending_images = {}
    for name, job in pending_jobs.items():
        if job.get("image_path"):
            try:
                data = client.download(job["image_path"])
                file = Path(cache) / (job["id"] + extension(job["image_path"], data))
                file.write_bytes(data)
                pending_images[name] = {"model": name, "image": str(file), "status": "pending",
                                        "job": job["id"], "created_at": job.get("created_at")}
            except RuntimeError:
                pass
    meta = next((j.get("metadata") or {} for j in newest.values() if isinstance(j.get("metadata"), dict)), {})
    case = {**base, "results": results, "pending_images": pending_images, "notes": notes, "_explicit_patient_id": explicit_pid}
    all_jobs = list(newest.values()) + list(pending_jobs.values())
    if all_jobs:
        case["anchor"] = max(parse_ts(j["created_at"]) for j in all_jobs).isoformat()
        case["exam_date"] = max(parse_ts(j["created_at"]) for j in all_jobs).date().isoformat()
    case["patient_id"] = (target_pid if explicit_pid else None) or meta.get("patient_id") or base.get("patient_id") or "UNKNOWN"
    return case
