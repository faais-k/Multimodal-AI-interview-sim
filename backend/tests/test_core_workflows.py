"""Core backend workflow tests covering fillers, decisions, reports, admin, storage, and session_extra (IS-09)."""

import json
import os
import time
import uuid
from unittest.mock import AsyncMock, patch

from backend.app.api.routes import admin as admin_mod
from backend.app.api.routes import final_decision as dec_mod
from backend.app.api.routes import report as rep_mod
from backend.app.api.routes import session_extra as sex_mod
from backend.app.api.routes import user as user_mod
from backend.app.core import filler_words as fw_mod
from backend.app.core import rate_limit as rl_mod
from backend.app.core import storage as storage_mod


def test_filler_words_labels_multiword_and_aggregation():
    empty = fw_mod.analyse_fillers("   ")
    assert empty["total_words"] == 0 and empty["fluency_label"] == "EXCELLENT"

    fluent = fw_mod.analyse_fillers(
        "We partitioned PostgreSQL tables by month and added covering indexes to cut query latency sharply."
    )
    assert fluent["fluency_label"] == "EXCELLENT"
    assert fluent["filler_count"] == 0

    heavy = fw_mod.analyse_fillers("um uh you know i mean like basically um uh like you know")
    assert heavy["fluency_label"] == "NEEDS IMPROVEMENT"
    assert heavy["by_category"]["hesitation"]["um"] == 2
    assert heavy["by_category"]["discourse"]["you know"] == 2

    fair = fw_mod.analyse_fillers("um we built the service with fastapi and tested every route clearly today")
    assert fair["fluency_label"] in {"GOOD", "FAIR"}

    agg = fw_mod.aggregate_filler_report([fluent, heavy])
    assert agg["total_fillers"] > 0
    assert any("STAR" in s for s in agg["suggestions"])
    assert any("um/uh" in s for s in agg["suggestions"])
    assert any("Like" in s for s in agg["suggestions"])
    assert "error" in fw_mod.aggregate_filler_report([])


def test_final_decision_pass_borderline_fail_and_missing(client, tmp_path, monkeypatch):
    monkeypatch.setattr(dec_mod, "_storage_dir", lambda: tmp_path)
    missing_sid = str(uuid.uuid4())
    assert client.post(f"/api/decision/{missing_sid}").status_code == 404

    for score, consistency, risk, expected in [
        (8.2, "HIGH", "LOW", "PASS"),
        (6.8, "LOW", "HIGH", "BORDERLINE"),
        (4.5, "LOW", "HIGH", "FAIL"),
    ]:
        sid = str(uuid.uuid4())
        sdir = tmp_path / sid
        sdir.mkdir()
        (sdir / "final_report.json").write_text(
            json.dumps({"final_score": score, "needs_human_review": expected != "PASS"}),
            encoding="utf-8",
        )
        (sdir / "analytics_report.json").write_text(
            json.dumps(
                {
                    "answer_quality": {"consistency": consistency},
                    "readiness_index": {"level": "MID"},
                    "skills_analysis": {"python": {"risk": risk}},
                }
            ),
            encoding="utf-8",
        )
        res = client.post(f"/api/decision/{sid}")
        assert res.status_code == 200
        assert res.json()["decision"] == expected
        saved = json.loads((sdir / "final_decision.json").read_text(encoding="utf-8"))
        assert saved["decision"] == expected


def test_report_endpoint_merges_artifacts_and_handles_missing(client, tmp_path, monkeypatch):
    rl_mod._request_counts.clear()
    monkeypatch.setattr(rep_mod, "_storage_dir", lambda: tmp_path)

    sid = str(uuid.uuid4())
    assert client.get(f"/api/report/{sid}").status_code == 404

    sdir = tmp_path / sid
    sdir.mkdir()
    assert client.get(f"/api/report/{sid}").status_code == 404

    (sdir / "final_report.json").write_text(
        json.dumps({"final_score": 7.8, "verdict": "PASS", "strengths": ["python"]}),
        encoding="utf-8",
    )
    (sdir / "analytics_report.json").write_text(
        json.dumps({"reviewer_summary": {"recommendation": ["Practice SQL", "Practice SQL", "Add metrics"]}}),
        encoding="utf-8",
    )
    (sdir / "final_decision.json").write_text(
        json.dumps({"decision": "PASS", "confidence": 0.78, "readiness_level": "MID", "reasons": ["Strong"]}),
        encoding="utf-8",
    )
    (sdir / "parsed_resume.json").write_text(
        json.dumps({"name": "Asha Menon", "email": "asha@example.org"}),
        encoding="utf-8",
    )
    res = client.get(f"/api/report/{sid}")
    assert res.status_code == 200
    body = res.json()
    assert body["candidate"]["name"] == "Asha Menon"
    assert body["decision"] == "PASS"
    assert body["suggestions"] == ["Practice SQL", "Add metrics"]


def test_storage_dir_env_override_and_atomic_write(tmp_path, monkeypatch):
    target_root = tmp_path / "custom_storage"
    monkeypatch.setenv("STORAGE_DIR", str(target_root))
    resolved = storage_mod.get_storage_dir()
    assert resolved == target_root and resolved.exists()

    out = resolved / "nested" / "data.json"
    storage_mod.write_json_atomic(out, {"hello": "world", "unicode": "café"})
    assert json.loads(out.read_text(encoding="utf-8")) == {"hello": "world", "unicode": "café"}


def test_admin_endpoints_fail_closed_and_return_mocked_data(client, monkeypatch):
    monkeypatch.setattr(admin_mod, "ADMIN_SECRET", "")
    assert client.get("/api/admin/sessions").status_code == 503

    monkeypatch.setattr(admin_mod, "ADMIN_SECRET", "topsecret")
    assert client.get("/api/admin/sessions", headers={"X-Admin-Secret": "wrong"}).status_code == 403

    with (
        patch.object(admin_mod, "list_sessions", new=AsyncMock(return_value=[{"session_id": "s1"}])),
        patch.object(admin_mod, "get_session_report", new=AsyncMock(return_value=None)),
        patch.object(admin_mod, "get_session_violations", new=AsyncMock(return_value=[{"type": "TAB_SWITCH"}])),
    ):
        headers = {"X-Admin-Secret": "topsecret"}
        assert client.get("/api/admin/sessions", headers=headers).json()["count"] == 1
        assert client.get("/api/admin/sessions/s1/report", headers=headers).status_code == 404
        assert client.get("/api/admin/sessions/s1/violations", headers=headers).json()["count"] == 1


def test_user_history_guest_and_no_db(client, monkeypatch):
    monkeypatch.setattr(user_mod, "db_available", lambda: False)
    res = client.get("/api/user/history")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "history": []}


def test_session_extra_jd_profile_and_status(client, tmp_path, monkeypatch):
    rl_mod._request_counts.clear()
    monkeypatch.setattr(sex_mod, "_storage_dir", lambda: tmp_path)
    sid = str(uuid.uuid4())
    sdir = tmp_path / sid
    sdir.mkdir()

    assert client.post("/api/session/job_description", json={}).status_code == 400
    assert (
        client.post(
            "/api/session/job_description",
            json={"session_id": sid, "job_role": "Backend", "job_description": "APIs", "company": "Co"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/session/candidate_profile",
            json={"session_id": sid, "name": "Asha", "expertise_level": "invalid"},
        ).status_code
        == 200
    )
    prof = json.loads((sdir / "candidate_profile.json").read_text(encoding="utf-8"))
    assert prof["expertise_level"] == "fresher"

    # Empty state -> not completed
    st = client.get(f"/api/session/status/{sid}")
    assert st.status_code == 200
    assert st.json()["has_active_question"] is False

    # Active unanswered question
    state_file = sdir / "interview_state.json"
    state_file.write_text(
        json.dumps({"questions_asked": [{"id": "q1", "question": "Hi?"}], "answers": {}, "cursor": {"stage": "intro"}}),
        encoding="utf-8",
    )
    st_active = client.get(f"/api/session/status/{sid}").json()
    assert st_active["has_active_question"] is True
    assert st_active["current_question"]["id"] == "q1"

    # Expired (>24h idle)
    old = time.time() - 26 * 3600
    os.utime(state_file, (old, old))
    assert client.get(f"/api/session/status/{sid}").json()["status"] == "expired"
