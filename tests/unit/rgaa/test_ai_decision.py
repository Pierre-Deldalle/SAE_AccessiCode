from dataclasses import dataclass

import pytest

from accessi_code.ai.schemas import RelevanceAnalysis, SensoryAnalysis
from accessi_code.models.result import TestStatus
from accessi_code.rgaa.ai_decision import (
    AI_MAX_ITEMS_ENV,
    DEFAULT_AI_MAX_ITEMS,
    Verdict,
    ai_item_limit,
    analysis_evidence,
    count_statuses,
    get_analyzer,
    sensory_status,
    status_from_verdict,
    worst_status,
)
from accessi_code.service.audit_services import AuditServices


@pytest.mark.parametrize(
    ("verdict", "confidence", "expected"),
    [
        (True, "high", TestStatus.PASS),
        (False, "medium", TestStatus.FAIL),
        (True, "low", TestStatus.NEEDS_REVIEW),
        (False, "low", TestStatus.NEEDS_REVIEW),
        (None, "high", TestStatus.NEEDS_REVIEW),
    ],
)
def test_status_from_verdict(verdict, confidence, expected) -> None:
    """Verify the status from verdict scenario.

    Args:
        verdict: Scenario value for verdict.
        confidence: Confidence supplied by the simulated model.
        expected: Expected output or verdict for this scenario.
    """
    assert status_from_verdict(verdict, confidence) is expected


def test_status_from_verdict_can_be_inverted() -> None:
    """Verify the status from verdict can be inverted scenario."""
    kwargs = {"when_true": TestStatus.FAIL, "when_false": TestStatus.PASS}
    assert status_from_verdict(True, "high", **kwargs) is TestStatus.FAIL
    assert status_from_verdict(False, "high", **kwargs) is TestStatus.PASS
    assert status_from_verdict(True, "low", **kwargs) is TestStatus.NEEDS_REVIEW


def test_worst_status_follows_conventions_priority() -> None:
    """Verify the worst status follows conventions priority scenario."""
    assert worst_status([TestStatus.PASS, TestStatus.NEEDS_REVIEW, TestStatus.FAIL]) is TestStatus.FAIL
    assert worst_status([TestStatus.NEEDS_REVIEW, TestStatus.ERROR]) is TestStatus.ERROR
    assert worst_status([TestStatus.PASS, TestStatus.NEEDS_REVIEW]) is TestStatus.NEEDS_REVIEW
    assert worst_status([TestStatus.PASS, TestStatus.NOT_APPLICABLE]) is TestStatus.PASS
    assert worst_status([]) is TestStatus.NOT_APPLICABLE


def test_count_statuses() -> None:
    """Verify the count statuses scenario."""
    counts = count_statuses([TestStatus.PASS, TestStatus.PASS, TestStatus.FAIL])
    assert counts["pass"] == 2
    assert counts["fail"] == 1
    assert counts["needs_review"] == 0


def test_get_analyzer() -> None:
    """Verify the get analyzer scenario."""
    analyzer = object()
    services = AuditServices(text_relevance_analyzer=analyzer)
    assert get_analyzer(services, "text_relevance_analyzer") is analyzer
    assert get_analyzer(services, "sensory_analyzer") is None
    assert get_analyzer(None, "text_relevance_analyzer") is None


def test_ai_item_limit(monkeypatch) -> None:
    """Verify the AI item limit scenario.

    Args:
        monkeypatch: Fixture that replaces dependencies for the duration of the test.
    """
    monkeypatch.delenv(AI_MAX_ITEMS_ENV, raising=False)
    assert ai_item_limit() == DEFAULT_AI_MAX_ITEMS
    monkeypatch.setenv(AI_MAX_ITEMS_ENV, "12")
    assert ai_item_limit() == 12
    monkeypatch.setenv(AI_MAX_ITEMS_ENV, "abc")
    assert ai_item_limit() == DEFAULT_AI_MAX_ITEMS
    monkeypatch.setenv(AI_MAX_ITEMS_ENV, "0")
    assert ai_item_limit() == DEFAULT_AI_MAX_ITEMS


def test_analysis_evidence() -> None:
    """Verify the analysis evidence scenario."""

    @dataclass
    class Analysis:
        """Model the analysis dependency used by these scenarios.

        Attributes:
            relevant: Scenario value for relevant.
            confidence: Confidence supplied by the simulated model.
        """

        relevant: bool
        confidence: str

    assert analysis_evidence(Analysis(True, "high")) == {"relevant": True, "confidence": "high"}
    assert analysis_evidence({"a": 1}) == {"a": 1}


@pytest.mark.parametrize(
    ("conveys", "relies_only", "alternative", "confidence", "expected", "expected_alternative"),
    [
        (False, None, None, "high", TestStatus.NOT_APPLICABLE, TestStatus.NOT_APPLICABLE),
        (True, True, None, "high", TestStatus.FAIL, TestStatus.NOT_APPLICABLE),
        (True, False, True, "high", TestStatus.PASS, TestStatus.PASS),
        (True, False, False, "high", TestStatus.PASS, TestStatus.FAIL),
        (True, False, None, "high", TestStatus.PASS, TestStatus.NEEDS_REVIEW),
        (True, None, None, "high", TestStatus.NEEDS_REVIEW, TestStatus.NEEDS_REVIEW),
        (None, None, None, "high", TestStatus.NEEDS_REVIEW, TestStatus.NEEDS_REVIEW),
        (True, True, None, "low", TestStatus.NEEDS_REVIEW, TestStatus.NEEDS_REVIEW),
    ],
)
def test_sensory_status(conveys, relies_only, alternative, confidence, expected, expected_alternative):
    """Verify the sensory status scenario.

    Args:
        conveys: Scenario value for conveys.
        relies_only: Scenario value for relies only.
        alternative: Scenario value for alternative.
        confidence: Confidence supplied by the simulated model.
        expected: Expected output or verdict for this scenario.
        expected_alternative: Scenario value for expected alternative.
    """
    analysis = SensoryAnalysis(conveys, relies_only, alternative, "", confidence=confidence)
    assert sensory_status(analysis) is expected
    assert sensory_status(analysis, judge_alternative=True) is expected_alternative


@pytest.mark.parametrize(
    ("status", "suggestion", "expected"),
    [
        (TestStatus.FAIL, " Plan d'accès ", "Corriger. Proposition : « Plan d'accès »."),
        (TestStatus.FAIL, None, "Corriger."),
        (TestStatus.FAIL, "  ", "Corriger."),
        (TestStatus.PASS, "Plan d'accès", "Corriger."),
        (TestStatus.NEEDS_REVIEW, "Plan d'accès", "Corriger."),
    ],
)
def test_verdict_adds_suggestion_only_to_a_fail(status, suggestion, expected) -> None:
    """Verify the verdict adds suggestion only to a fail scenario.

    Args:
        status: Status supplied to or expected from the check.
        suggestion: Correction supplied by the simulated model.
        expected: Expected output or verdict for this scenario.
    """
    analysis = RelevanceAnalysis(False, "x", confidence="high", suggestion=suggestion)
    assert Verdict(status, analysis=analysis).recommendation("Corriger.") == expected


def test_verdict_without_analysis_has_no_suggestion() -> None:
    """Verify that verdict without analysis has no suggestion."""
    verdict = Verdict(TestStatus.FAIL, reason="error")
    assert verdict.suggestion is None
    assert verdict.recommendation("Corriger.") == "Corriger."
