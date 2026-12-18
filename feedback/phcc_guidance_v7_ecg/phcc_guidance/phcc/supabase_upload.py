"""Supabase integration: authenticate owner account, upload medical image crop, and create a pending job.

All credentials (URL, publishable key, owner email/password) are loaded strictly from environment
variables / .env (never hardcoded in source code). Local disease predictions/probabilities are never uploaded.
"""
import json
import mimetypes
import os
import pathlib
import threading
import uuid

from dotenv import load_dotenv

from .config import CONFIG, Config, ROOT

ACCEPTED_LABELS = frozenset({"tongue", "skin", "burn", "wound", "retina", "external_eye"})
EYE_LABELS_PRIORITY = ("left_eye", "right_eye", "both_centre", "both_left", "both_right", "both_up", "both_down")


class SupabaseConfigError(RuntimeError):
    """Raised when required Supabase environment variables are missing."""


class SupabaseValidationError(ValueError):
    """Raised when an image file or category label is invalid."""


def _load_env(cfg: Config = CONFIG) -> dict:
    load_dotenv(ROOT / ".env", override=False)
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.environ.get("SUPABASE_PUBLISHABLE_KEY") or os.environ.get("SUPABASE_KEY") or "").strip()
    email = (os.environ.get("SUPABASE_USER_EMAIL") or os.environ.get("SUPABASE_EMAIL") or "").strip()
    password = os.environ.get("SUPABASE_USER_PASSWORD") or os.environ.get("SUPABASE_PASSWORD") or ""
    bucket = (os.environ.get("SUPABASE_BUCKET") or cfg.supabase_bucket).strip()
    table = (os.environ.get("SUPABASE_JOBS_TABLE") or cfg.supabase_table).strip()
    return {
        "url": url,
        "key": key,
        "email": email,
        "password": password,
        "bucket": bucket,
        "table": table,
    }


def is_configured(cfg: Config = CONFIG) -> tuple[bool, str]:
    env = _load_env(cfg)
    missing = [k for k, name in (
        ("url", "SUPABASE_URL"),
        ("key", "SUPABASE_PUBLISHABLE_KEY"),
        ("email", "SUPABASE_USER_EMAIL"),
        ("password", "SUPABASE_USER_PASSWORD"),
    ) if not env[k]]
    if missing:
        return False, "Missing environment variable(s): " + ", ".join(missing)
    return True, ""


def _create_authenticated_client(env: dict):
    from supabase import create_client

    client = create_client(env["url"], env["key"])
    auth_res = client.auth.sign_in_with_password({
        "email": env["email"],
        "password": env["password"],
    })
    user = getattr(auth_res, "user", None)
    session = getattr(auth_res, "session", None)
    if user is None or not getattr(user, "id", None):
        raise RuntimeError("Supabase authentication succeeded without returning an authenticated user UUID.")
    if session is not None and getattr(session, "access_token", None):
        client.postgrest.auth(session.access_token)
    return client, str(user.id)


def _resolve_person_id(patient_id: str | None, cfg: Config = CONFIG) -> str | None:
    login_file = cfg.capture_dir.parent / "aadhaar_login.json"
    if login_file.is_file():
        try:
            data = json.loads(login_file.read_text(encoding="utf-8"))
            masked = str(data.get("masked_aadhaar") or "").strip()
            if masked:
                return masked
            pid = str(data.get("patient_id") or "").strip()
            if pid:
                return f"XXXX XXXX {pid[-4:]}" if pid.isdigit() and len(pid) == 12 else pid
        except Exception:
            pass
    pid = (patient_id or "").strip()
    if pid.isdigit() and len(pid) == 12:
        return f"XXXX XXXX {pid[-4:]}"
    return pid or None


def _insert_prediction_job(client, table: str, user_id: str, storage_path: str,
                           input_label: str, person_id: str | None = None) -> dict:
    """Insert a pending job into public.prediction_jobs using input_label and person_id (never true_label)."""
    row = {
        "user_id": user_id,
        "image_path": storage_path,
        "input_label": input_label,
        "status": "pending",
    }
    if person_id:
        row["person_id"] = person_id

    for attempt in range(3):
        try:
            res = client.table(table).insert(row).execute()
            break
        except Exception as exc:
            msg = str(exc)
            missing_col = "PGRST204" in msg or "does not exist" in msg or "Could not find" in msg
            if missing_col and "person_id" in msg and "person_id" in row:
                row = {k: v for k, v in row.items() if k != "person_id"}
                continue
            if missing_col and "user_id" in msg and "user_id" in row:
                row = {k: v for k, v in row.items() if k != "user_id"}
                continue
            raise
    rows = getattr(res, "data", None) or []
    return rows[0] if rows else {"image_path": storage_path, "input_label": input_label, "status": "pending"}


def upload_medical_image(image_path: str | pathlib.Path, input_label: str,
                         cfg: Config = CONFIG, session_id: str | None = None,
                         patient_id: str | None = None) -> dict:
    """Authenticate as owner, upload image to medical-images/<user_uuid>/..., and create pending prediction job.

    Sends ONLY the image file and its category label (input_label). Never sends local predictions.
    """
    label = (input_label or "").strip().lower()
    if label not in ACCEPTED_LABELS:
        raise SupabaseValidationError(
            f"Unsupported category '{input_label}'. Accepted: {sorted(ACCEPTED_LABELS)}"
        )

    img_file = pathlib.Path(image_path)
    if not img_file.is_file():
        raise SupabaseValidationError(f"Image file not found: {img_file}")

    ok, err = is_configured(cfg)
    if not ok:
        raise SupabaseConfigError(err)
    env = _load_env(cfg)

    try:
        client, user_uuid = _create_authenticated_client(env)
    except Exception as exc:
        raise RuntimeError(f"Supabase auth failed: {exc}") from exc

    ext = img_file.suffix.lower() or ".jpg"
    mime = mimetypes.guess_type(str(img_file))[0] or "image/jpeg"
    unique = f"{session_id}_{label}" if session_id else f"{uuid.uuid4().hex[:10]}_{label}"
    storage_path = f"{user_uuid}/{unique}_{uuid.uuid4().hex[:6]}{ext}"

    try:
        data = img_file.read_bytes()
        client.storage.from_(env["bucket"]).upload(
            path=storage_path,
            file=data,
            file_options={"content-type": mime, "upsert": "false"},
        )
    except Exception as exc:
        raise RuntimeError(f"Supabase storage upload failed ({env['bucket']}/{storage_path}): {exc}") from exc

    person_id = _resolve_person_id(patient_id, cfg)
    try:
        job = _insert_prediction_job(client, env["table"], user_uuid, storage_path, label, person_id=person_id)
    except Exception as exc:
        raise RuntimeError(f"Supabase database insert failed ({env['table']}): {exc}") from exc

    return {
        "status": "uploaded",
        "bucket": env["bucket"],
        "table": env["table"],
        "user_uuid": user_uuid,
        "person_id": person_id,
        "storage_path": storage_path,
        "input_label": label,
        "job_status": job.get("status", "pending"),
        "job_id": job.get("id"),
    }


def select_upload_candidates(result_doc: dict, session_dir: pathlib.Path) -> list[dict]:
    """Select eligible images from a completed/partial exam result:
      - tongue -> input_label 'tongue'
      - wound  -> input_label 'wound'
      - burn   -> input_label 'burn'
      - skin (allergy/rash exam) -> input_label 'skin'
      - eye exam -> at most ONE image (left_eye or right_eye first, else any captured eye image) -> 'external_eye'
      - mouth and ecg_placement -> skipped (not in accepted labels)
    """
    images = result_doc.get("images") or []
    by_label = {img.get("label"): img for img in images if img.get("label") and img.get("file")}
    candidates = []

    for lbl in ("tongue", "wound", "burn", "skin"):
        if lbl in by_label:
            img = by_label[lbl]
            candidates.append({
                "source_label": lbl,
                "input_label": lbl,
                "file": img["file"],
                "path": session_dir / img["file"],
            })

    if "pain_area" in by_label:
        img = by_label["pain_area"]
        candidates.append({
            "source_label": "pain_area",
            "input_label": "wound",
            "file": img["file"],
            "path": session_dir / img["file"],
        })

    # For eyes, send ONLY one image: prefer left_eye or right_eye, else any available eye image.
    chosen_eye = None
    for lbl in EYE_LABELS_PRIORITY:
        if lbl in by_label:
            chosen_eye = by_label[lbl]
            break
    if chosen_eye is None:
        for img in images:
            lbl = img.get("label") or ""
            if lbl.startswith("both_") or lbl.endswith("_eye"):
                chosen_eye = img
                break
    if chosen_eye is not None:
        candidates.append({
            "source_label": chosen_eye["label"],
            "input_label": "external_eye",
            "file": chosen_eye["file"],
            "path": session_dir / chosen_eye["file"],
        })

    return candidates


def upload_session_results(result_doc: dict, session_dir: pathlib.Path, cfg: Config = CONFIG) -> dict:
    """Upload eligible images from a saved session directory to Supabase, handling all errors gracefully."""
    session_id = result_doc.get("session_id")
    person_id = _resolve_person_id(result_doc.get("patient_id"), cfg)
    candidates = select_upload_candidates(result_doc, session_dir)
    if not candidates:
        return {"status": "no_eligible_images", "uploads": [], "errors": []}

    ok, msg = is_configured(cfg)
    if not ok:
        return {"status": "skipped", "reason": msg, "uploads": [], "errors": []}

    uploads, errors = [], []
    for item in candidates:
        try:
            res = upload_medical_image(
                item["path"], item["input_label"], cfg=cfg,
                session_id=session_id, patient_id=person_id,
            )
            res["source_label"] = item["source_label"]
            uploads.append(res)
        except Exception as exc:
            print(f"[SUPABASE] upload failed for {item['source_label']} ({item['input_label']}): {exc}")
            errors.append({
                "source_label": item["source_label"],
                "input_label": item["input_label"],
                "error": str(exc),
            })

    status = "uploaded" if uploads and not errors else "partial" if uploads else "failed"
    return {"status": status, "uploads": uploads, "errors": errors}
