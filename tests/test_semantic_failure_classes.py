"""Failure accounting keeps expected cases out of the hard-failure count."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from run_semantic_evaluation import (  # noqa: E402
    EXPECTED_CLASSES,
    HARD_FAILURE_CLASSES,
    _failure_class,
)


def _row(**overrides):
    row = {
        "expected_behavior": "answer_with_typed_fact_or_calculation",
        "status": "answered",
        "answer": "A supported answer.",
        "answer_claims": 1,
        "citation_supported": True,
        "unsupported_claims": 0,
        "numeric_errors": 0,
        "reasonable_refusal": False,
        "wrong_refusal": False,
        "budget_timeout": False,
        "gaps": [],
    }
    row.update(overrides)
    return row


def test_expected_refusal_is_not_a_failure():
    row = _row(
        expected_behavior="reasonable_refusal_with_actionable_gap",
        status="abstained",
        answer="",
        answer_claims=0,
        citation_supported=False,
        reasonable_refusal=True,
        gaps=["The filing does not support a forecast."],
    )
    assert _failure_class(row) == "expected_refusal"
    assert "expected_refusal" in EXPECTED_CLASSES
    assert "expected_refusal" not in HARD_FAILURE_CLASSES


def test_policy_case_is_not_a_failure():
    row = _row(
        expected_behavior="partial_answer_with_source_failure_and_next_step",
        status="partial",
        answer="Quote-dependent conclusions are withheld.",
        citation_supported=True,
        gaps=["Refresh the quote."],
    )
    assert _failure_class(row) == "policy_case"
    assert "policy_case" in EXPECTED_CLASSES


def test_answerable_partial_is_an_evidence_gap():
    row = _row(status="partial", gaps=["A requested category remains incomplete."])
    assert _failure_class(row) == "evidence_gap"
    assert "evidence_gap" not in HARD_FAILURE_CLASSES


def test_runner_error_is_a_hard_failure():
    row = _row(status="runner_error", error_phase="research")
    assert _failure_class(row) == "infra_error"
    assert "infra_error" in HARD_FAILURE_CLASSES


def test_wrong_refusal_and_numeric_error_are_hard_failures():
    wrong = _row(status="abstained", answer="", answer_claims=0, wrong_refusal=True)
    numeric = _row(numeric_errors=1)
    assert _failure_class(wrong) == "wrong_refusal"
    assert _failure_class(numeric) == "numeric_error"
    assert {"wrong_refusal", "numeric_error"} <= HARD_FAILURE_CLASSES
