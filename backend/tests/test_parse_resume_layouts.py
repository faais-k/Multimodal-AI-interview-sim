"""Multi-layout synthetic resume parser accuracy tests (IS-04)."""

from collections import defaultdict

from backend.app.api.routes.parse_resume import build_parsed_schema
from backend.tests.fixtures.synthetic_resumes import build_synthetic_resumes


def _digits(s: str) -> str:
    return "".join(ch for ch in (s or "") if ch.isdigit())


def _measure_layouts():
    resumes = build_synthetic_resumes()
    assert len(resumes) == 42
    stats = defaultdict(lambda: {"n": 0, "name": 0, "email": 0, "phone": 0, "skills": 0, "projects": 0})
    for idx, item in enumerate(resumes):
        parsed = build_parsed_schema(f"syn_{idx}.pdf", item["text"])
        exp = item["expected"]
        st = stats[item["layout"]]
        st["n"] += 1
        if (parsed.get("name") or "").strip().lower() == exp["name"].lower():
            st["name"] += 1
        if (parsed.get("email") or "").strip().lower() == exp["email"].lower():
            st["email"] += 1
        if any(exp["phone_digits"][-7:] in _digits(p) for p in parsed.get("phones", [])):
            st["phone"] += 1
        got_skills = set(parsed.get("skills", []))
        if set(exp["skills"]).issubset(got_skills):
            st["skills"] += 1
        if len(parsed.get("projects", [])) >= 1:
            st["projects"] += 1
    return stats


def test_parse_resume_layout_accuracy_across_42_synthetic_resumes():
    stats = _measure_layouts()
    assert len(stats) == 7
    for layout, st in stats.items():
        n = st["n"]
        assert st["name"] == n, f"{layout}: name {st['name']}/{n}"
        assert st["email"] == n, f"{layout}: email {st['email']}/{n}"
        assert st["phone"] == n, f"{layout}: phone {st['phone']}/{n}"
        assert st["skills"] == n, f"{layout}: skills {st['skills']}/{n}"
        assert st["projects"] == n, f"{layout}: projects {st['projects']}/{n}"
