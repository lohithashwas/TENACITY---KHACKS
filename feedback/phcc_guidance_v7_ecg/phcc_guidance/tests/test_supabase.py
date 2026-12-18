import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest

from phcc import supabase_conv, supabase_upload
from phcc.config import Config


def _make_session_dir(tmp_path, labels, name="sess1"):
    sdir = tmp_path / name
    (sdir / "images").mkdir(parents=True, exist_ok=True)
    imgs = []
    for lbl in labels:
        rel = f"images/{lbl}.jpg"
        (sdir / rel).write_bytes(b"\xff\xd8\xff\xe0fake-jpeg")
        imgs.append({"label": lbl, "file": rel})
    doc = {"session_id": name, "images": imgs}
    return sdir, doc


def test_select_upload_candidates_rules(tmp_path):
    # Mouth is skipped; tongue/wound/burn/skin map to their exact accepted labels; eye sends ONE image -> external_eye
    sdir, doc = _make_session_dir(tmp_path, ["mouth", "tongue", "wound", "burn", "skin", "both_centre", "left_eye", "right_eye"], "s1")
    cands = supabase_upload.select_upload_candidates(doc, sdir)
    assert [(c["source_label"], c["input_label"]) for c in cands] == [
        ("tongue", "tongue"),
        ("wound", "wound"),
        ("burn", "burn"),
        ("skin", "skin"),
        ("left_eye", "external_eye"),
    ]

    # If left_eye/right_eye were not reached (ended early), falls back to any captured eye image (e.g. both_centre)
    sdir2, doc2 = _make_session_dir(tmp_path, ["both_centre", "both_left"], "s2")
    cands2 = supabase_upload.select_upload_candidates(doc2, sdir2)
    assert [(c["source_label"], c["input_label"]) for c in cands2] == [("both_centre", "external_eye")]

    # Mouth-only or ECG-only produces zero eligible candidates
    sdir3, doc3 = _make_session_dir(tmp_path, ["mouth", "ecg_placement"], "s3")
    assert supabase_upload.select_upload_candidates(doc3, sdir3) == []


def test_upload_medical_image_rejects_invalid_label_and_missing_env(tmp_path, monkeypatch):
    img = tmp_path / "mouth.jpg"
    img.write_bytes(b"123")
    with pytest.raises(supabase_upload.SupabaseValidationError):
        supabase_upload.upload_medical_image(img, "mouth")

    for k in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_KEY",
              "SUPABASE_USER_EMAIL", "SUPABASE_EMAIL", "SUPABASE_USER_PASSWORD", "SUPABASE_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(supabase_upload, "load_dotenv", lambda *a, **kw: False)

    t_img = tmp_path / "tongue.jpg"
    t_img.write_bytes(b"123")
    with pytest.raises(supabase_upload.SupabaseConfigError):
        supabase_upload.upload_medical_image(t_img, "tongue")


def test_upload_medical_image_auth_storage_and_job_insert(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    monkeypatch.setenv("SUPABASE_USER_EMAIL", "owner@example.com")
    monkeypatch.setenv("SUPABASE_USER_PASSWORD", "secret-pw")

    img = tmp_path / "tongue.jpg"
    img.write_bytes(b"jpeg-bytes")

    fake_bucket = MagicMock()
    fake_table = MagicMock()
    fake_table.insert.return_value.execute.return_value = SimpleNamespace(
        data=[{"id": "job-uuid-1", "status": "pending", "input_label": "tongue"}]
    )

    fake_client = MagicMock()
    fake_client.auth.sign_in_with_password.return_value = SimpleNamespace(
        user=SimpleNamespace(id="owner-uuid-1234"),
        session=SimpleNamespace(access_token="jwt-token"),
    )
    fake_client.storage.from_.return_value = fake_bucket
    fake_client.table.return_value = fake_table

    with patch("supabase.create_client", return_value=fake_client):
        res = supabase_upload.upload_medical_image(
            img, "tongue", cfg=Config(capture_dir=tmp_path / "results"), session_id="sess99", patient_id="234567890123"
        )

    assert res["status"] == "uploaded"
    assert res["user_uuid"] == "owner-uuid-1234"
    assert res["person_id"] == "XXXX XXXX 0123"
    assert res["storage_path"].startswith("owner-uuid-1234/sess99_tongue_")
    assert res["input_label"] == "tongue"
    inserted_row = fake_table.insert.call_args[0][0]
    assert inserted_row["person_id"] == "XXXX XXXX 0123"
    assert res["job_status"] == "pending"
    assert res["job_id"] == "job-uuid-1"

    fake_client.storage.from_.assert_called_once_with("medical-images")
    upload_kw = fake_bucket.upload.call_args.kwargs
    assert upload_kw["path"] == res["storage_path"]
    assert upload_kw["file"] == b"jpeg-bytes"

    inserted = fake_table.insert.call_args.args[0]
    assert inserted["input_label"] == "tongue"
    assert inserted["status"] == "pending"
    assert "true_label" not in inserted
    assert "probabilities" not in inserted


def test_insert_retries_without_user_id_if_column_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    monkeypatch.setenv("SUPABASE_USER_EMAIL", "owner@example.com")
    monkeypatch.setenv("SUPABASE_USER_PASSWORD", "secret-pw")

    img = tmp_path / "eye.jpg"
    img.write_bytes(b"jpeg-bytes")

    fake_table = MagicMock()
    fake_table.insert.return_value.execute.side_effect = [
        RuntimeError("PGRST204: Could not find the 'user_id' column of 'prediction_jobs'"),
        SimpleNamespace(data=[{"id": "job-2", "status": "pending", "input_label": "external_eye"}]),
    ]
    fake_client = MagicMock()
    fake_client.auth.sign_in_with_password.return_value = SimpleNamespace(
        user=SimpleNamespace(id="owner-uuid-1234"),
        session=SimpleNamespace(access_token="jwt-token"),
    )
    fake_client.table.return_value = fake_table

    with patch("supabase.create_client", return_value=fake_client):
        res = supabase_upload.upload_medical_image(img, "external_eye", cfg=Config(capture_dir=tmp_path / "results"))

    assert res["job_id"] == "job-2"
    second_row = fake_table.insert.call_args_list[1].args[0]
    assert second_row == {
        "image_path": res["storage_path"],
        "input_label": "external_eye",
        "status": "pending",
    }


def test_upload_session_results_handles_errors_gracefully(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    monkeypatch.setenv("SUPABASE_USER_EMAIL", "owner@example.com")
    monkeypatch.setenv("SUPABASE_USER_PASSWORD", "secret-pw")

    sdir, doc = _make_session_dir(tmp_path, ["tongue"])
    with patch("phcc.supabase_upload.upload_medical_image", side_effect=RuntimeError("network down")):
        out = supabase_upload.upload_session_results(doc, sdir, Config())

    assert out["status"] == "failed"
    assert out["uploads"] == []
    assert len(out["errors"]) == 1
    assert "network down" in out["errors"][0]["error"]


def test_send_conversation_turn_to_second_supabase(monkeypatch):
    monkeypatch.setenv("CONV_SUPABASE_URL", "https://conv.supabase.co")
    monkeypatch.setenv("CONV_SUPABASE_KEY", "conv-key")
    monkeypatch.setenv("CONV_SUPABASE_TABLE", "conversation_messages")

    fake_table = MagicMock()
    fake_table.insert.return_value.execute.return_value = SimpleNamespace(
        data=[{"id": "row-1", "interview_id": "iv1", "turn_index": 1}]
    )
    fake_client = MagicMock()
    fake_client.table.return_value = fake_table

    doc = {
        "interview_id": "iv1",
        "patient_id": "P-22",
        "language": "en",
        "matched_categories": ["fever"],
        "recommended_exams": ["oral", "breathing"],
        "safety": {"emergency_escalated": False},
    }
    qa = {
        "question_id": "main_complaint",
        "category": "opening",
        "question_en": "Hello! What health problem brings you here today?",
        "question_ta": "வணக்கம்!",
        "question_shown": "Hello! What health problem brings you here today?",
        "transcript_text": "I have fever",
        "choice_id": None,
        "source": "speech",
        "detected_language": "en",
        "answered_at": "2026-12-18T03:05:00+05:30",
    }

    with patch("supabase.create_client", return_value=fake_client):
        res = supabase_conv.send_conversation_turn(doc, qa, 1, Config())

    assert res["status"] == "saved"
    assert res["table"] == "conversation_messages"
    inserted = fake_table.insert.call_args.args[0]
    assert inserted["interview_id"] == "iv1"
    assert inserted["patient_reply"] == "I have fever"
    assert inserted["turn_index"] == 1
    assert inserted["matched_categories"] == ["fever"]
