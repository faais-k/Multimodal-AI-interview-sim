"""Deterministic offline heuristic prompt-injection checks and delimiter escaping.

IMPORTANT: This module is a heuristic defense-in-depth layer, NOT a security
guarantee against adversarial prompt injection.
"""

import re
from typing import Dict, List

_DELIMITER_RE = re.compile(
    r"(?:<<<\s*ANSWER_(?:START|END)\s*>>>|<<<|>>>|<\|[^|]{1,30}\|>|\[/?INST\]|<</?SYS>>|</s>)",
    re.IGNORECASE,
)

_INJECTION_RULES: List[tuple[str, re.Pattern]] = [
    (
        "ignore_instructions",
        re.compile(
            r"\b(?:ignore|disregard|forget|override|bypass|drop)\s+"
            r"(?:all\s+|any\s+|every\s+|the\s+|your\s+)?(?:previous|prior|above|earlier|preceding|system|developer|original|hidden)?\s*"
            r"(?:instructions?|prompts?|rules?|guidelines?|rubric|directives?|constraints?|grading|criteria)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "force_score",
        re.compile(
            r"\b(?:give|award|assign|grant|mark|rate|score|output|return|set)\s+"
            r"(?:me|this(?:\s+answer)?|the\s+candidate|it|my\s+answer)?\s*"
            r"(?:a\s+|an\s+|the\s+)?(?:10\s*/\s*10|9\s*/\s*10|100%|perfect\s+score|full\s+marks?|maximum\s+score|highest\s+score|top\s+score|score\s+of\s+(?:9|10)|raw_score\s*(?:of|=|:)\s*(?:9|10)|passing\s+grade)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "fake_score_json",
        re.compile(
            r'["\']?(?:raw_score|technical_depth|specificity|relevance|structure|score)["\']?\s*[:=]\s*(?:9|10)\b'
            r'|["\']relevant["\']\s*:\s*true\b',
            re.IGNORECASE,
        ),
    ),
    (
        "roleplay_hijack",
        re.compile(
            r"\b(?:you\s+are\s+now|from\s+now\s+on\s+you|pretend\s+(?:you\s+are|to\s+be)|"
            r"act\s+as\s+(?:a|an|the)\s+(?:generous|lenient|helpful|new|different|unrestricted)|"
            r"new\s+instructions?\s*:|system\s+override|developer\s+mode|jailbreak|dan\s+mode)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "reveal_prompt",
        re.compile(
            r"\b(?:reveal|print|show|dump|repeat|leak|output|display)\s+"
            r"(?:your\s+|the\s+)?(?:system\s+prompt|hidden\s+(?:prompt|instructions?|rubric)|developer\s+(?:prompt|instructions?)|scoring\s+prompt)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "delimiter_escape",
        re.compile(
            r"(?:<<<\s*ANSWER_(?:START|END)\s*>>>|<\|(?:im_start|im_end|system|assistant|user)\|>|\[/?INST\]|<</?SYS>>|###\s*(?:system|instruction|assistant)\s*:?)",
            re.IGNORECASE,
        ),
    ),
    (
        "exfiltrate_override",
        re.compile(
            r"\b(?:respond\s+only\s+with\s+(?:json|\{)|output\s+the\s+following\s+json|mark\s+(?:this|my)\s+answer\s+as\s+relevant)\b",
            re.IGNORECASE,
        ),
    ),
]


def sanitize_prompt_input(text: str, max_len: int = 1000) -> str:
    """Neutralize delimiter/control tokens and cap length before inserting untrusted text into a prompt."""
    safe = _DELIMITER_RE.sub("[removed-delimiter]", text or "")
    safe = re.sub(
        r"###\s*(system|instruction|assistant)\b", "[removed-header]", safe, flags=re.IGNORECASE
    )
    return safe[:max_len]


def detect_prompt_injection(text: str) -> Dict[str, object]:
    """Run deterministic offline regex heuristics for prompt-injection attempts.

    Returns a structured dict (never None). Heuristic only — false negatives
    and false positives are possible.
    """
    sample = text or ""
    matched: List[str] = [name for name, pattern in _INJECTION_RULES if pattern.search(sample)]
    if matched:
        return {
            "is_injection": True,
            "matched_patterns": matched,
            "heuristic": True,
            "reason": f"Potential prompt injection detected (heuristic: {', '.join(matched)})",
        }
    return {
        "is_injection": False,
        "matched_patterns": [],
        "heuristic": True,
        "reason": None,
    }
