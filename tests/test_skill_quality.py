"""Deepeval quality tests for critical skills using Ollama + Gemma 4 E4B.

These tests require a running Ollama instance with gemma4:e4b pulled.
Skipped automatically when Ollama is not available.

Run: pytest tests/test_skill_quality.py -v
Skip: pytest tests/ -m "not llm" --ignore=tests/test_skill_quality.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
MODEL_NAME = os.environ.get("EVAL_MODEL", "gemma4:e4b")

# CPU inference on large skill files can be slow; deepeval defaults to ~88s
os.environ.setdefault("DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE", "300")


def ollama_available() -> bool:
    try:
        import urllib.request

        req = urllib.request.Request(f"{OLLAMA_BASE_URL}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=5):
            return True
    except Exception:
        return False


pytestmark = [
    pytest.mark.llm,
    pytest.mark.skipif(not ollama_available(), reason="Ollama not running"),
]


def run_with_skill(skill_rel_path: str, user_input: str) -> str:
    """Send skill content as system prompt + user input to Ollama, return response."""
    skill_path = REPO_ROOT / skill_rel_path
    if not skill_path.exists():
        pytest.skip(f"Skill file not found: {skill_rel_path}")

    skill_content = skill_path.read_text(encoding="utf-8")

    try:
        import ollama as ollama_client

        client = ollama_client.Client(host=OLLAMA_BASE_URL)
        response = client.chat(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": skill_content},
                {"role": "user", "content": user_input},
            ],
            options={"temperature": 0.1, "num_predict": 1024},
        )
        return response["message"]["content"]
    except Exception as exc:
        pytest.skip(f"Ollama call failed: {exc}")


def _try_import_deepeval():
    try:
        from deepeval.metrics import AnswerRelevancyMetric
        from deepeval.models import OllamaModel
        from deepeval.test_case import LLMTestCase

        return AnswerRelevancyMetric, OllamaModel, LLMTestCase
    except ImportError:
        pytest.skip("deepeval not installed")


GOLDEN_CASES = [
    {
        "skill": "skills/guide/SKILL.md",
        "input": "How do I initialize a Rhino Health session and login?",
        "expected": "Use RhinoSession and call login() with your credentials.",
    },
    {
        "skill": "skills/write/SKILL.md",
        "input": "Write code to compute the mean of a column across federated sites.",
        "expected": "A Python script using rhino_health.lib.metrics.Mean with session.login() and metric execution.",
    },
    {
        "skill": "skills/metrics/SKILL.md",
        "input": "What metric should I use for survival analysis with censored data?",
        "expected": "KaplanMeier for survival curves, CoxPH for proportional hazards regression.",
    },
]


@pytest.mark.parametrize(
    "case",
    GOLDEN_CASES,
    ids=[c["skill"].split("/")[1] for c in GOLDEN_CASES],
)
def test_skill_answer_relevancy(case):
    AnswerRelevancyMetric, OllamaModel, LLMTestCase = _try_import_deepeval()

    actual_output = run_with_skill(case["skill"], case["input"])

    model = OllamaModel(model=MODEL_NAME, base_url=OLLAMA_BASE_URL, temperature=0)

    test_case = LLMTestCase(
        input=case["input"],
        actual_output=actual_output,
        expected_output=case["expected"],
    )

    metric = AnswerRelevancyMetric(threshold=0.6, model=model)
    metric.measure(test_case)

    assert metric.score >= metric.threshold, (
        f"AnswerRelevancy {metric.score:.2f} < {metric.threshold} "
        f"for {case['skill']}: {metric.reason}"
    )
