"""Characterization tests locking current outputs before IS-08 refactoring."""

import json
import uuid

import pytest

from backend.app.api.routes import aggregate_scores as agg_mod
from backend.app.api.routes import analytics_report as an_mod
from backend.app.core import interview_flow


def _seed_session(tmp_path):
    sid = str(uuid.uuid4())
    sdir = tmp_path / sid
    (sdir / "scores").mkdir(parents=True)
    (sdir / "posture").mkdir(parents=True)

    (sdir / "parsed_resume.json").write_text(
        json.dumps({"name": "Asha Menon", "skills": ["python", "docker", "redis"]}),
        encoding="utf-8",
    )
    (sdir / "candidate_profile.json").write_text(
        json.dumps({"name": "Asha Menon", "expertise_level": "intermediate"}),
        encoding="utf-8",
    )
    (sdir / "job_description.json").write_text(
        json.dumps({"job_role": "Backend Engineer", "company": "Example Corp"}),
        encoding="utf-8",
    )
    (sdir / "interview_plan.json").write_text(
        json.dumps(
            {
                "questions": [
                    {"id": "q1", "type": "technical", "question": "Explain Python GIL.", "skill_target": "python"},
                    {"id": "q2", "type": "technical", "question": "Explain Docker layers.", "skill_target": "docker"},
                    {"id": "q3", "type": "technical", "question": "Explain SQL joins.", "skill_target": "sql"},
                ]
            }
        ),
        encoding="utf-8",
    )
    (sdir / "interview_state.json").write_text(
        json.dumps(
            {
                "session_id": sid,
                "completed": False,
                "questions_asked": [
                    {"id": "q1", "question": "Explain Python GIL.", "skill_target": "python"},
                    {"id": "followup_python_1", "question": "Give a GIL example.", "skill_target": "python"},
                    {"id": "q2", "question": "Explain Docker layers.", "skill_target": "docker"},
                    {"id": "q3", "question": "Explain SQL joins.", "skill_target": "sql"},
                ],
                "answers": {
                    "q1": {"question": "Explain Python GIL.", "answer": "GIL serializes bytecode.", "score": 8.0},
                    "followup_python_1": {"question": "Give a GIL example.", "answer": "Use multiprocessing.", "score": 8.0},
                    "q2": {"question": "Explain Docker layers.", "answer": "Union filesystem layers.", "score": 5.0},
                    "q3": {"question": "Explain SQL joins.", "answer": "Skipped", "score": None, "skipped": True},
                },
            }
        ),
        encoding="utf-8",
    )
    scores = {
        "q1.json": {
            "question_id": "q1",
            "question_type": "technical",
            "raw_score": 8.0,
            "cosine_raw_score": 7.5,
            "weight": 0.3,
            "similarity": 0.68,
            "needs_human_review": False,
            "skill_target": "python",
            "scorer": "cosine",
            "scoring_method": "cosine_similarity",
            "filler_stats": {"total_words": 20, "filler_count": 1, "fluency_score": 8.5, "by_category": {"hesitation": {"um": 1}}},
        },
        "followup_python_1.json": {
            "question_id": "followup_python_1",
            "question_type": "followup",
            "raw_score": 8.0,
            "cosine_raw_score": 8.0,
            "weight": 0.1,
            "similarity": 0.72,
            "needs_human_review": False,
            "skill_target": "python",
            "scorer": "cosine",
            "scoring_method": "cosine_similarity",
            "filler_stats": {"total_words": 15, "filler_count": 0, "fluency_score": 10.0, "by_category": {}},
        },
        "q2.json": {
            "question_id": "q2",
            "question_type": "technical",
            "raw_score": 5.0,
            "cosine_raw_score": 5.0,
            "weight": 0.3,
            "similarity": 0.42,
            "needs_human_review": True,
            "skill_target": "docker",
            "scorer": "cosine",
            "scoring_method": "cosine_similarity",
            "filler_stats": {"total_words": 10, "filler_count": 0, "fluency_score": 10.0, "by_category": {}},
        },
    }
    for fname, body in scores.items():
        (sdir / "scores" / fname).write_text(json.dumps(body), encoding="utf-8")
    (sdir / "posture" / "p1.json").write_text(
        json.dumps({"metrics": {"posture_score": 0.85, "posture_label": "GOOD"}}),
        encoding="utf-8",
    )
    (sdir / "violations.json").write_text(
        json.dumps([{"type": "TAB_SWITCH"}, {"type": "WINDOW_BLUR"}]),
        encoding="utf-8",
    )
    return sid, sdir


def test_aggregate_and_analytics_characterization(client, tmp_path, monkeypatch):
    sid, sdir = _seed_session(tmp_path)
    monkeypatch.setattr(agg_mod, "_storage_dir", lambda: tmp_path)
    monkeypatch.setattr(an_mod, "_storage_dir", lambda: tmp_path)

    agg_res = client.post(f"/api/aggregate/{sid}")
    assert agg_res.status_code == 200
    agg_body = agg_res.json()
    assert agg_body["final_score"] == 6.71
    assert agg_body["verdict"] == "BORDERLINE"
    assert agg_body["needs_human_review"] is True

    report = json.loads((sdir / "final_report.json").read_text(encoding="utf-8"))
    assert report["questions_counted"] == 3
    assert report["total_questions_answered"] == 4
    assert report["completed_questions"] == 3
    assert report["skipped_questions"] == 1
    assert report["coverage_pct"] == 0.67
    assert report["incomplete"] is False
    assert report["strengths"] == ["python"]
    assert report["weak_areas"] == ["docker"]
    assert report["not_assessed"] == ["redis"]
    assert report["violations_summary"] == {
        "total": 2,
        "by_type": {"WINDOW_BLUR": 1, "TAB_SWITCH": 1, "FULLSCREEN_EXIT": 0},
        "flagged": False,
    }
    assert report["posture_summary"] == {
        "total_snapshots": 1,
        "good_posture_pct": 100.0,
        "most_common_label": "GOOD",
        "avg_score": 0.85,
    }
    assert report["filler_word_summary"]["affected_answers"] == 1
    assert report["filler_word_summary"]["total_fillers"] == 1

    an_res = client.post(f"/api/analytics/{sid}")
    assert an_res.status_code == 200
    assert an_res.json()["readiness_level"] == "JUNIOR-MID"

    analytics = json.loads((sdir / "analytics_report.json").read_text(encoding="utf-8"))
    assert analytics["strengths"] == ["python"]
    assert analytics["weak_areas"] == ["docker"]
    assert analytics["not_assessed"] == ["redis"]
    assert analytics["followup_analysis"] == {
        "total_questions": 3,
        "total_followups": 1,
        "followup_ratio": 0.33,
        "by_skill": {"python": 1},
    }
    assert analytics["answer_quality"] == {
        "avg_similarity": 0.61,
        "low_score_answers": 1,
        "consistency": "HIGH",
        "risk_signal": "STABLE",
    }
    assert analytics["readiness_index"] == {
        "level": "JUNIOR-MID",
        "confidence": 0.67,
        "risk": "HIGH",
        "interview_quality": "GOOD",
    }
    assert any("docker" in r.lower() for r in analytics["reviewer_summary"]["recommendation"])
    assert any("filler" in r.lower() for r in analytics["reviewer_summary"]["recommendation"])
    assert any("posture" in r.lower() for r in analytics["reviewer_summary"]["recommendation"])


def test_decide_next_question_lifecycle_characterization(tmp_path):
    sid = "sess-char-flow"
    sdir = tmp_path / sid
    sdir.mkdir(parents=True)
    state = {
        "session_id": sid,
        "candidate": {"name": "Asha", "projects": [{"name": "PulseBoard"}]},
        "cursor": {"stage": "intro", "last_question_id": None},
        "questions_asked": [],
        "answers": {},
        "turns": [],
        "completed": False,
        "followup_count": 0,
    }
    interview_flow.write_state(tmp_path, sid, state)
    plan = {
        "job_role": "Backend Engineer",
        "company": "Example Corp",
        "questions": [
            {"id": "tech_1", "type": "technical", "question": "Explain indexes.", "skill_target": "sql"}
        ],
    }

    q_intro = interview_flow.decide_next_question(tmp_path, sid, plan)
    assert q_intro["id"] == "intro_1"
    assert q_intro["type"] == "self_intro"

    st = interview_flow.read_state(tmp_path, sid)
    st["cursor"]["stage"] = "project"
    st["cursor"]["last_question_id"] = "intro_1"
    st["answers"]["intro_1"] = {"answer": "Hi", "score": 8.0}
    interview_flow.write_state(tmp_path, sid, st)

    q_proj = interview_flow.decide_next_question(tmp_path, sid, plan)
    assert q_proj["id"] == "project_1"
    assert q_proj["type"] == "project"

    st = interview_flow.read_state(tmp_path, sid)
    st["cursor"]["stage"] = "technical"
    st["cursor"]["last_question_id"] = "project_1"
    st["answers"]["project_1"] = {"answer": "Built API", "score": 8.0}
    interview_flow.write_state(tmp_path, sid, st)

    q_tech = interview_flow.decide_next_question(tmp_path, sid, plan)
    assert q_tech["id"] == "tech_1"

    st = interview_flow.read_state(tmp_path, sid)
    st["cursor"]["last_question_id"] = "tech_1"
    st["answers"]["tech_1"] = {"answer": "B-tree", "score": 8.0}
    st["turns"].append({"role": "candidate", "id": "tech_1", "text": "B-tree", "score": 8.0})
    interview_flow.write_state(tmp_path, sid, st)

    # Short answer triggers a follow-up before wrap-up in current logic
    q_followup = interview_flow.decide_next_question(tmp_path, sid, plan)
    assert q_followup["type"] == "followup"
    assert q_followup["id"].startswith("followup_")

    st = interview_flow.read_state(tmp_path, sid)
    st["cursor"]["last_question_id"] = q_followup["id"]
    st["answers"][q_followup["id"]] = {"answer": "Detailed B-tree example in PostgreSQL.", "score": 8.0}
    st["turns"].append({"role": "candidate", "id": q_followup["id"], "text": "Detailed B-tree example in PostgreSQL.", "score": 8.0})
    interview_flow.write_state(tmp_path, sid, st)

    # Current logic allows up to 2 follow-ups before moving to wrap-up when short
    q_followup_2 = interview_flow.decide_next_question(tmp_path, sid, plan)
    assert q_followup_2["type"] == "followup"
    assert q_followup_2["id"].startswith("followup_")

    st = interview_flow.read_state(tmp_path, sid)
    st["cursor"]["last_question_id"] = q_followup_2["id"]
    st["answers"][q_followup_2["id"]] = {"answer": "Second detailed B-tree example.", "score": 8.0}
    st["turns"].append({"role": "candidate", "id": q_followup_2["id"], "text": "Second detailed B-tree example.", "score": 8.0})
    interview_flow.write_state(tmp_path, sid, st)

    q_wrap = interview_flow.decide_next_question(tmp_path, sid, plan)
    assert q_wrap["type"] == "wrapup"
    assert q_wrap["is_final"] is True

    st = interview_flow.read_state(tmp_path, sid)
    st["cursor"]["last_question_id"] = q_wrap["id"]
    st["answers"][q_wrap["id"]] = {"answer": "None", "score": 8.0}
    interview_flow.write_state(tmp_path, sid, st)

    q_wait = interview_flow.decide_next_question(tmp_path, sid, plan)
    assert q_wait["status"] == "awaiting_wrapup_answer"

    st = interview_flow.read_state(tmp_path, sid)
    st["completed"] = True
    interview_flow.write_state(tmp_path, sid, st)
    assert interview_flow.decide_next_question(tmp_path, sid, plan)["status"] == "completed"
