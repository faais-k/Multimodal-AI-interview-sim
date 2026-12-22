"""Resume skills extraction tests (IS-03)."""

from backend.app.api.routes.parse_resume import build_parsed_schema, extract_skills


def test_extract_skills_ignores_urls_emails_and_phones():
    text = (
        "Priya Nair\n"
        "priya.github.docker@example.com | +91 98765 43210\n"
        "https://github.com/priya-nair | https://www.linkedin.com/in/priya-nair\n"
        "gitlab.com/priya/portfolio | bitbucket.org/priya/demo\n"
        "Skills\n"
        "Python, FastAPI, PostgreSQL, Docker\n"
    )
    skills = extract_skills(text, "Python, FastAPI, PostgreSQL, Docker", candidate_name="Priya Nair")
    assert {"python", "fastapi", "postgresql", "docker"}.issubset(set(skills))
    for noise in {"http", "https", "www", "com", "org", "github", "gitlab", "bitbucket", "linkedin"}:
        assert noise not in skills


def test_extract_skills_ignores_candidate_name_tokens():
    # Synthetic name intentionally contains skill-like words to verify filtering
    text = "Spark Swift\nBackend engineer building APIs with Python and Redis.\n"
    skills = extract_skills(text, "Python, Redis", candidate_name="Spark Swift")
    assert "python" in skills and "redis" in skills
    assert "spark" not in skills
    assert "swift" not in skills


def test_extract_skills_preserves_explicit_github_skill_without_url_leak():
    text = "Maya Lin\nSkills\nPython, Git, GitHub, Kubernetes, TypeScript\n"
    skills = extract_skills(
        text, "Python, Git, GitHub, Kubernetes, TypeScript", candidate_name="Maya Lin"
    )
    assert {"python", "git", "github", "kubernetes", "typescript"}.issubset(set(skills))


def test_build_parsed_schema_passes_extracted_name_to_skill_filter():
    resume = (
        "Spark Go\n"
        "spark.go@example.org | +1 (555) 123-4567\n"
        "https://github.com/spark-go\n\n"
        "SKILLS\n"
        "Python, SQL, React, AWS\n"
    )
    parsed = build_parsed_schema("synthetic.pdf", resume)
    assert parsed["name"] == "Spark Go"
    assert {"python", "sql", "react", "aws"}.issubset(set(parsed["skills"]))
    assert "https" not in parsed["skills"]
    assert "github" not in parsed["skills"]
    assert "spark" not in parsed["skills"]
    assert "go" not in parsed["skills"]
