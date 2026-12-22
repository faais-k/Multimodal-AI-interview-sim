"""Tests for Hugging Face revision pinning and dependency compatibility (IS-06)."""

import pytest

from backend.app.core import ml_models


def test_sentence_model_revisions_are_full_sha_pins():
    for model_id, rev in ml_models._SENTENCE_MODEL_REVISIONS.items():
        assert len(rev) == 40, f"{model_id} should have a 40-char commit SHA pin"
        assert all(c in "0123456789abcdef" for c in rev.lower())


def test_resolve_llm_revision_requires_explicit_pin_by_default(monkeypatch):
    monkeypatch.delenv("HF_LLM_REVISION", raising=False)
    monkeypatch.delenv("HF_ALLOW_UNPINNED_MODELS", raising=False)
    monkeypatch.setattr(ml_models, "HF_LLM_REVISION", "")
    with pytest.raises(RuntimeError, match="HF_LLM_REVISION"):
        ml_models._resolve_llm_revision()


def test_resolve_llm_revision_accepts_env_sha(monkeypatch):
    sha = "a" * 40
    monkeypatch.setenv("HF_LLM_REVISION", sha)
    assert ml_models._resolve_llm_revision() == sha


def test_installed_transformers_tokenizers_hub_versions_compatible():
    import huggingface_hub
    import tokenizers
    import transformers

    assert transformers.__version__.startswith("4.")
    assert int(huggingface_hub.__version__.split(".")[0]) < 1
    assert tuple(int(x) for x in tokenizers.__version__.split(".")[:2]) < (0, 22)
