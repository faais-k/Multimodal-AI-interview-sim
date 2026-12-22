import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException

from backend.app.core.auth import get_optional_user
from backend.app.core.db_ops import save_final_report, update_session_status
from backend.app.core.filler_words import aggregate_filler_report
from backend.app.core.scoring_config import QUESTION_TYPE_WEIGHTS
from backend.app.core.validation import validate_session_id

router = APIRouter()

DEFAULT_PASS_THRESHOLD = 6.0
MIN_COVERAGE_FOR_AUTO_DECISION = 0.7


def _storage_dir() -> Path:
    from backend.app.core.storage import get_storage_dir

    return get_storage_dir()


def _scores_dir(session_id: str) -> Path:
    return _storage_dir() / session_id / "scores"


def _state_path(session_id: str) -> Path:
    return _storage_dir() / session_id / "interview_state.json"


def _plan_path(session_id: str) -> Path:
    return _storage_dir() / session_id / "interview_plan.json"


def _read_json(p: Path) -> Dict[str, Any]:
    return json.loads(p.read_text(encoding="utf-8"))


def _safe_read_json(p: Path) -> Dict[str, Any]:
    if not p.exists():
        return {}
    try:
        return _read_json(p)
    except Exception:
        return {}


def _safe_read_list(p: Path) -> List[dict]:
    if not p.exists():
        return []
    try:
        data = _read_json(p)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _load_plan_info(session_id: str) -> tuple[List[str], Dict[str, Dict[str, Any]]]:
    plan_path = _plan_path(session_id)
    if not plan_path.exists():
        return [], {}
    plan = _read_json(plan_path)
    plan_questions = plan.get("questions", [])
    expected_qids = [q.get("id") for q in plan_questions]
    plan_questions_map = {q.get("id"): q for q in plan_questions if q.get("id")}
    return expected_qids, plan_questions_map


def _collect_score_data(score_files: List[Path]):
    scores: Dict[str, Any] = {}
    needs_human_questions: List[str] = []
    per_type: Dict[str, List[float]] = {}
    total_weighted_sum = 0.0
    total_weight_sum = 0.0

    for f in score_files:
        try:
            data = _read_json(f)
        except Exception:
            continue

        qid = data.get("question_id") or f.stem
        raw = data.get("raw_score") if data.get("raw_score") is not None else data.get("score")
        qtype = data.get("question_type") or data.get("type") or "technical"
        weight = data.get("weight")
        if weight is None:
            weight = QUESTION_TYPE_WEIGHTS.get(qtype, {}).get("weight", 0.2)
        needs_review = bool(data.get("needs_human_review", False))

        scores[qid] = {
            "raw_score": raw,
            "question_type": qtype,
            "weight": weight,
            "similarity": data.get("similarity"),
            "needs_human_review": needs_review,
            "top_matches": data.get("top_matches", []),
            "skill_target": data.get("skill_target", ""),
            "filler_stats": data.get("filler_stats", {}),
        }
        if needs_review:
            needs_human_questions.append(qid)
        per_type.setdefault(qtype, []).append(raw if raw is not None else 0.0)
        if raw is not None:
            total_weighted_sum += float(raw) * float(weight)
            total_weight_sum += float(weight)

    return scores, needs_human_questions, per_type, total_weighted_sum, total_weight_sum


def _compute_coverage_and_verdict(
    expected_qids: List[str],
    scores: Dict[str, Any],
    final_score: float,
    pass_threshold: float,
    needs_human_questions: List[str],
):
    expected_count = len(expected_qids) if expected_qids else None
    answered_plan_count = sum(1 for qid in scores if qid in expected_qids)
    coverage_pct = None
    incomplete = False
    if expected_count:
        coverage_pct = min(1.0, answered_plan_count / expected_count)
        if coverage_pct < MIN_COVERAGE_FOR_AUTO_DECISION and answered_plan_count < 2:
            incomplete = True

    if incomplete:
        verdict = "INCOMPLETE"
    elif final_score >= pass_threshold and not needs_human_questions:
        verdict = "PASS"
    elif final_score >= pass_threshold:
        verdict = "BORDERLINE"
    else:
        verdict = "FAIL"
    return expected_count, coverage_pct, incomplete, verdict


def _compute_skill_coverage(resume_skills: List[str], scores: Dict[str, Any]):
    resume_skills_map = {s.lower(): s for s in resume_skills}
    skill_buckets: Dict[str, List[float]] = {k: [] for k in resume_skills_map}
    skill_needs_review: Dict[str, int] = {k: 0 for k in resume_skills_map}

    for data in scores.values():
        target_raw = str(data.get("skill_target", "")).strip()
        if not target_raw:
            continue
        target = target_raw.lower()
        skill_buckets.setdefault(target, [])
        skill_needs_review.setdefault(target, 0)
        resume_skills_map.setdefault(target, target_raw)
        if data.get("raw_score") is not None:
            skill_buckets[target].append(float(data["raw_score"]))
        if data.get("needs_human_review"):
            skill_needs_review[target] += 1

    skill_coverage: Dict[str, Dict[str, Any]] = {}
    for sk_l, vals in skill_buckets.items():
        tested = bool(vals)
        skill_coverage[sk_l] = {
            "tested": tested,
            "avg_score": round(sum(vals) / len(vals), 2) if tested else None,
            "questions": len(vals),
            "needs_review": bool(skill_needs_review.get(sk_l, 0)),
            "status": "assessed" if tested else "not_assessed",
        }

    strengths = [
        k for k, v in skill_coverage.items() if v["tested"] and (v["avg_score"] or 0) >= 7.5
    ]
    weak_areas = [
        k for k, v in skill_coverage.items() if v["tested"] and (v["avg_score"] or 10) < 6.5
    ]
    not_assessed = [k for k, v in skill_coverage.items() if not v["tested"]]
    return skill_coverage, strengths, weak_areas, not_assessed


def _build_question_breakdown(
    session_dir: Path,
    state: Dict[str, Any],
    answers: Dict[str, Any],
    scores: Dict[str, Any],
    plan_questions_map: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    questions_asked = (
        state.get("questions_asked", []) if isinstance(state.get("questions_asked"), list) else []
    )
    asked_map = {q.get("id"): q for q in questions_asked if q.get("id")}
    followup_counts: Dict[str, int] = {}
    for qid in answers:
        if str(qid).startswith("followup"):
            target = str((scores.get(qid, {}) or {}).get("skill_target", "")).lower()
            if target:
                followup_counts[target] = followup_counts.get(target, 0) + 1

    breakdown: List[Dict[str, Any]] = []
    for qid, ans in answers.items():
        q_text = (
            ans.get("question")
            or asked_map.get(qid, {}).get("question")
            or plan_questions_map.get(qid, {}).get("question", "")
        )
        q_type = scores.get(qid, {}).get("question_type") or plan_questions_map.get(qid, {}).get(
            "type", "technical"
        )
        q_skill = (
            scores.get(qid, {}).get("skill_target")
            or asked_map.get(qid, {}).get("skill_target")
            or plan_questions_map.get(qid, {}).get("skill_target", "")
        )
        q_skill_l = str(q_skill).strip().lower()
        safe_qid = re.sub(r"[^a-zA-Z0-9_\-]", "_", str(qid))[:80]
        score_data = _safe_read_json(session_dir / "scores" / f"{safe_qid}.json")
        is_skipped = ans.get("skipped") is True
        q_score = (
            None
            if is_skipped
            else (
                score_data.get("raw_score")
                or scores.get(qid, {}).get("raw_score")
                or ans.get("score")
            )
        )
        breakdown.append(
            {
                "question": q_text,
                "question_id": qid,
                "answer": ans.get("answer", ""),
                "answer_preview": str(ans.get("answer", ""))[:120],
                "skill_target": q_skill_l,
                "score": q_score,
                "skipped": is_skipped,
                "answer_status": "skipped" if is_skipped else "answered",
                "question_type": q_type,
                "type": q_type,
                "followups": (
                    0 if str(qid).startswith("followup") else followup_counts.get(q_skill_l, 0)
                ),
                "llm_evaluation": score_data.get("llm_evaluation"),
                "relevance_check": score_data.get("relevance_check"),
                "scoring_method": "skipped" if is_skipped else score_data.get("scoring_method"),
                "scorer": "skipped" if is_skipped else score_data.get("scorer", "cosine"),
                "cosine_raw_score": score_data.get("cosine_raw_score"),
            }
        )
    return breakdown


def _summarize_posture(session_dir: Path) -> Dict[str, Any]:
    posture_dir = session_dir / "posture"
    posture_items = []
    for pf in posture_dir.glob("*.json") if posture_dir.exists() else []:
        data = _safe_read_json(pf)
        if data:
            posture_items.append(data.get("metrics", {}))
    posture_scores = [
        float(m["posture_score"]) for m in posture_items if m.get("posture_score") is not None
    ]
    labels = [
        str(m.get("posture_label", "")).strip()
        for m in posture_items
        if str(m.get("posture_label", "")).strip()
    ]
    label_counts = Counter(labels)
    return {
        "total_snapshots": len(posture_items),
        "good_posture_pct": (
            round((sum(1 for s in posture_scores if s >= 0.7) / len(posture_scores)) * 100, 1)
            if posture_scores
            else 0
        ),
        "most_common_label": label_counts.most_common(1)[0][0] if label_counts else None,
        "avg_score": round(sum(posture_scores) / len(posture_scores), 2) if posture_scores else 0.0,
    }


def _summarize_fillers(scores: Dict[str, Any]) -> Dict[str, Any]:
    filler_reports = [
        d["filler_stats"] for d in scores.values() if isinstance(d.get("filler_stats"), dict)
    ]
    if not filler_reports:
        return {
            "total_words": 0,
            "total_fillers": 0,
            "overall_ratio": 0.0,
            "avg_fluency_score": 10.0,
            "by_category": {},
            "top_fillers": [],
            "suggestions": [],
            "affected_answers": 0,
        }
    summary = aggregate_filler_report(filler_reports)
    summary["affected_answers"] = sum(
        1 for r in filler_reports if int(r.get("filler_count", 0) or 0) > 0
    )
    return summary


def _summarize_violations(session_dir: Path) -> Dict[str, Any]:
    violations = _safe_read_list(session_dir / "violations.json")
    by_type = {"WINDOW_BLUR": 0, "TAB_SWITCH": 0, "FULLSCREEN_EXIT": 0}
    for v in violations:
        t = str(v.get("type", "UNKNOWN"))
        by_type[t] = by_type.get(t, 0) + 1
    return {"total": len(violations), "by_type": by_type, "flagged": len(violations) >= 12}


@router.post("/aggregate/{session_id}")
async def aggregate_scores(
    session_id: str,
    pass_threshold: float = DEFAULT_PASS_THRESHOLD,
    user: dict = Depends(get_optional_user),
):
    validate_session_id(session_id)
    session_dir = _storage_dir() / session_id
    scores_dir = _scores_dir(session_id)

    if not session_dir.exists():
        raise HTTPException(status_code=404, detail="session not found")

    state = _safe_read_json(_state_path(session_id))
    answers = state.get("answers", {}) if isinstance(state.get("answers", {}), dict) else {}
    skipped_count = sum(
        1 for ans in answers.values() if isinstance(ans, dict) and ans.get("skipped") is True
    )
    score_files = list(scores_dir.glob("*.json")) if scores_dir.exists() else []
    if not score_files and not answers:
        raise HTTPException(status_code=404, detail="no score files present")

    expected_qids, plan_questions_map = _load_plan_info(session_id)
    scores, needs_human_questions, per_type, total_weighted_sum, total_weight_sum = (
        _collect_score_data(score_files)
    )
    final_score = round(total_weighted_sum / total_weight_sum, 2) if total_weight_sum > 0 else 0.0
    expected_count, coverage_pct, incomplete, verdict = _compute_coverage_and_verdict(
        expected_qids, scores, final_score, pass_threshold, needs_human_questions
    )
    needs_human_overall = verdict in {"BORDERLINE", "FAIL", "INCOMPLETE"}

    per_type_summary = {
        t: {
            "count": len(vals),
            "avg_raw": round(sum(vals) / len(vals), 2) if vals else None,
            "total_raw": round(sum(vals), 2),
        }
        for t, vals in per_type.items()
    }
    parsed_resume = _safe_read_json(session_dir / "parsed_resume.json")
    resume_skills = [str(s).strip() for s in parsed_resume.get("skills", []) if str(s).strip()]
    skill_coverage, strengths, weak_areas, not_assessed = _compute_skill_coverage(
        resume_skills, scores
    )

    total_questions_answered = len(answers)
    report = {
        "session_id": session_id,
        "final_score": final_score,
        "verdict": verdict,
        "pass_threshold": pass_threshold,
        "needs_human_review": needs_human_overall,
        "questions_counted": len(scores),
        "total_questions_answered": total_questions_answered,
        "completed_questions": max(total_questions_answered - skipped_count, 0),
        "skipped_questions": skipped_count,
        "expected_questions": expected_count,
        "coverage_pct": round(coverage_pct, 2) if coverage_pct is not None else None,
        "completion_pct": round(coverage_pct, 2) if coverage_pct is not None else None,
        "incomplete": incomplete,
        "needs_human_questions": needs_human_questions,
        "per_type_summary": per_type_summary,
        "skills_analysis": skill_coverage,
        "skill_coverage": skill_coverage,
        "question_breakdown": _build_question_breakdown(
            session_dir, state, answers, scores, plan_questions_map
        ),
        "posture_summary": _summarize_posture(session_dir),
        "filler_word_summary": _summarize_fillers(scores),
        "violations_summary": _summarize_violations(session_dir),
        "strengths": strengths,
        "weak_areas": weak_areas,
        "not_assessed": not_assessed,
        "skill_scores": {
            k: v["avg_score"] for k, v in skill_coverage.items() if v["avg_score"] is not None
        },
        "scores": scores,
    }

    out_path = session_dir / "final_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    try:
        analytics_doc = _safe_read_json(session_dir / "analytics_report.json")
        await save_final_report(
            session_id, report, analytics_doc, user_id=user.get("uid") if user else None
        )
        from backend.app.models.session import SessionStatus

        await update_session_status(
            session_id, SessionStatus.INTERVIEW_COMPLETE, {"final_score": report.get("final_score")}
        )
    except Exception as _mongo_err:
        print(f"⚠️  MongoDB report save skipped: {_mongo_err}")

    state_path = _state_path(session_id)
    if state_path.exists():
        try:
            st = _read_json(state_path)
            st.setdefault("meta", {})
            st["meta"]["final_score"] = final_score
            st["meta"]["final_report_path"] = str(out_path)
            st["completed"] = True
            state_path.write_text(json.dumps(st, indent=2), encoding="utf-8")
        except Exception:
            pass

    return {
        "status": "ok",
        "final_score": final_score,
        "verdict": verdict,
        "needs_human_review": needs_human_overall,
        "report_path": str(out_path),
    }
