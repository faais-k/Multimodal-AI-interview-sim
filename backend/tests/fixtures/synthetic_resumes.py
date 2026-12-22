"""Synthetic resume generator across 7 layouts (42 resumes) for IS-04.

All names, emails, phone numbers, URLs, companies, and projects are 100% synthetic.
"""

from typing import Dict, List

_PROFILES = [
    ("Asha Menon", "asha.menon@example.org", "+91 98450 11223", "Backend Engineer", "Bengaluru",
     ["Python", "FastAPI", "PostgreSQL", "Docker"], "PulseBoard", "React, FastAPI, Redis"),
    ("Daniel Brooks", "daniel.brooks@example.com", "+1 415-555-0142", "Full-Stack Developer", "Austin",
     ["TypeScript", "React", "Node.js", "MongoDB"], "LedgerFlow", "TypeScript, Node.js, PostgreSQL"),
    ("Neha Kulkarni", "neha.kulkarni@example.net", "+91 98201 33445", "Data Engineer", "Pune",
     ["Python", "SQL", "Spark", "Airflow"], "StreamVault", "Python, Spark, Kafka"),
    ("Mateo Silva", "mateo.silva@example.org", "+1 312-555-0198", "ML Engineer", "Chicago",
     ["Python", "PyTorch", "Scikit-learn", "Kubernetes"], "SignalScout", "PyTorch, FastAPI, Docker"),
    ("Hana Sato", "hana.sato@example.com", "+1 206-555-0177", "Platform Engineer", "Seattle",
     ["Go", "Docker", "Kubernetes", "Terraform"], "MeshGuard", "Go, gRPC, Kubernetes"),
    ("Omar Farooq", "omar.farooq@example.org", "+44 20 7946 0192", "Software Engineer", "London",
     ["Java", "Spring", "PostgreSQL", "AWS"], "RouteGrid", "Java, Spring, PostgreSQL"),
]


def build_synthetic_resumes() -> List[Dict]:
    """Return 42 synthetic resumes (6 profiles x 7 layouts) with expected ground truth."""
    items: List[Dict] = []
    for name, email, phone, role, city, skills, proj_name, proj_stack in _PROFILES:
        slug = name.lower().replace(" ", "-")
        skills_csv = ", ".join(skills)
        base_proj_desc = (
            f"Built {proj_name} to streamline workflow automation and analytics with automated tests "
            f"and clear REST API documentation."
        )
        truth = {
            "name": name,
            "email": email,
            "phone_digits": "".join(ch for ch in phone if ch.isdigit()),
            "skills": [s.lower() for s in skills],
            "has_project": True,
        }

        layouts = {
            "classic_stacked": (
                f"{name}\n{role} - {city}\n{email} | {phone}\n"
                f"https://github.com/{slug}\n\n"
                f"SUMMARY\nExperienced {role} building reliable backend and web systems.\n\n"
                f"SKILLS\n{skills_csv}\n\n"
                f"PROJECTS\n{proj_name} | {proj_stack}\n- {base_proj_desc}\n\n"
                f"EDUCATION\nB.Tech Computer Science, Example Institute, 2021\n"
            ),
            "pipe_header": (
                f"{name} | {role} | {city} | {email} | {phone}\n"
                f"Portfolio: https://github.com/{slug}\n\n"
                f"TECHNICAL SKILLS:\n{skills_csv}\n\n"
                f"PROJECTS:\n{proj_name} — {proj_stack}\n- {base_proj_desc}\n\n"
                f"EDUCATION:\nB.Sc Computer Science, Metro University, 2020\n"
            ),
            "bullet_header": (
                f"{name} • {role} • {city}\n{email} • {phone} • linkedin.com/in/{slug}\n\n"
                f"## Skills\n{skills_csv}\n\n"
                f"## Projects\n{proj_name} ({proj_stack})\n• {base_proj_desc}\n\n"
                f"## Education\nMaster of Science in CS, State College, 2022\n"
            ),
            "comma_header": (
                f"{name}, {role}, {city}\nEmail: {email}, Tel: {phone}\n\n"
                f"1. Summary\nFocused on maintainable services and cloud deployments.\n\n"
                f"2. Technical Skills\n{skills_csv}\n\n"
                f"3. Projects\n{proj_name} - {proj_stack}\n* {base_proj_desc}\n\n"
                f"4. Education\nBachelor of Engineering, North Institute, 2021\n"
            ),
            "dash_header": (
                f"{name} — {role} — {city}\n{email} | {phone}\n\n"
                f"CORE COMPETENCIES\n{skills_csv}\n\n"
                f"PERSONAL PROJECTS\n{proj_name} | {proj_stack}\n- {base_proj_desc}\n\n"
                f"ACADEMIC BACKGROUND\nB.Tech Information Technology, City College, 2020\n"
            ),
            "compact_mixed": (
                f"{name} | {email} | https://github.com/{slug}\n{phone} · {city}\n\n"
                f"TECH STACK:\n{skills_csv}\n\n"
                f"SELECTED PROJECTS\n{proj_name}\n{base_proj_desc} Stack: {proj_stack}.\n\n"
                f"EDUCATION\nM.Tech Software Systems, Tech University, 2023\n"
            ),
            "all_caps_minimal": (
                f"{name.upper()}\n{email}  {phone}\n\n"
                f"SKILLS\n{skills_csv}\n\n"
                f"PROJECTS\nWork Flow {proj_name} | {proj_stack}\n"
                f"- {base_proj_desc}\n\n"
                f"EDUCATION\nB.Sc Data Science, Central University, 2022\n"
            ),
        }

        for layout_name, text in layouts.items():
            items.append({"layout": layout_name, "text": text, "expected": truth})
    return items
