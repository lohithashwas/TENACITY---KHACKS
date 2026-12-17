"""Second Supabase database sync for patient voice/intake conversation messages (Q&A turns).

Keeps conversation history separate from the medical-image Supabase project to avoid overloading one DB.
Credentials (CONV_SUPABASE_URL, CONV_SUPABASE_KEY) are read strictly from .env / environment variables.
"""
import os
import threading

from dotenv import load_dotenv

from .config import CONFIG, Config, ROOT


def _load_conv_env(cfg: Config = CONFIG) -> dict:
    load_dotenv(ROOT / ".env", override=False)
    url = (os.environ.get("CONV_SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.environ.get("CONV_SUPABASE_KEY") or "").strip()
    table = (os.environ.get("CONV_SUPABASE_TABLE") or cfg.conv_supabase_table).strip()
    return {"url": url, "key": key, "table": table}


def is_conv_configured(cfg: Config = CONFIG) -> tuple[bool, str]:
    env = _load_conv_env(cfg)
    if not env["url"] or not env["key"]:
        return False, "Missing CONV_SUPABASE_URL or CONV_SUPABASE_KEY"
    return True, ""


def build_turn_row(interview_doc: dict, qa_entry: dict, turn_index: int) -> dict:
    return {
        "interview_id": interview_doc.get("interview_id"),
        "patient_id": interview_doc.get("patient_id"),
        "language": interview_doc.get("language"),
        "turn_index": turn_index,
        "question_id": qa_entry.get("question_id"),
        "category": qa_entry.get("category"),
        "question_en": qa_entry.get("question_en"),
        "question_ta": qa_entry.get("question_ta"),
        "question_shown": qa_entry.get("question_shown"),
        "patient_reply": qa_entry.get("transcript_text") or "",
        "choice_id": qa_entry.get("choice_id"),
        "source": qa_entry.get("source"),
        "detected_language": qa_entry.get("detected_language"),
        "matched_categories": interview_doc.get("matched_categories") or [],
        "recommended_exams": interview_doc.get("recommended_exams") or [],
        "emergency_escalated": bool(interview_doc.get("safety", {}).get("emergency_escalated")),
        "answered_at": qa_entry.get("answered_at"),
    }


def send_conversation_turn(interview_doc: dict, qa_entry: dict, turn_index: int, cfg: Config = CONFIG) -> dict:
    """Insert one question + patient-reply row into the second Supabase project."""
    ok, msg = is_conv_configured(cfg)
    if not ok:
        return {"status": "skipped", "reason": msg}
    env = _load_conv_env(cfg)
    row = build_turn_row(interview_doc, qa_entry, turn_index)
    try:
        from supabase import create_client
        client = create_client(env["url"], env["key"])
        res = client.table(env["table"]).insert(row).execute()
        data = getattr(res, "data", None) or []
        return {"status": "saved", "table": env["table"], "row": data[0] if data else row}
    except Exception as exc:
        print(f"[CONV_SUPABASE] insert failed ({env['table']}): {exc}")
        return {"status": "failed", "table": env["table"], "error": str(exc)}


def sync_conversation_turn_async(interview_doc: dict, qa_entry: dict, turn_index: int, cfg: Config = CONFIG) -> None:
    """Fire-and-forget background sync so the voice intake UI never waits on the network."""
    ok, _ = is_conv_configured(cfg)
    if not ok:
        return
    threading.Thread(
        target=send_conversation_turn,
        args=(interview_doc, qa_entry, turn_index, cfg),
        daemon=True,
    ).start()
