import asyncio
from typing import Any

import pytest

from evals.models.case import EvalCase
from evals.models.result import EvalStatus
from evals.runners.runner import EvalRunner
from evals.tasks.base import TernaryEvalTask


def create_case(
    case_id: str,
    *,
    actual: bool | None,
    expected: bool | None,
    confidence: str = "high",
) -> EvalCase:
    """Prepare the case used by the scenario.

    Args:
        case_id: Scenario value for case ID.
        actual: Observed value passed to the comparison.
        expected: Expected output or verdict for this scenario.
        confidence: Confidence supplied by the simulated model.

    Returns:
        The result or test double prepared for the scenario.
    """
    return EvalCase(
        id=case_id,
        input_data={
            "actual": actual,
            "confidence": confidence,
        },
        expected={
            "relevant": expected,
        },
    )


class RelevantTask(TernaryEvalTask):
    """Model the relevant task dependency used by these scenarios."""

    name = "relevant"

    async def execute(
        self,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> dict[str, Any]:
        """Simulate task execution for the scenario.

        Args:
            case: Input and expected data for this evaluation case.
            prompt_template: Replacement prompt used by the scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        return {
            "relevant": case.input_data["actual"],
            "confidence": case.input_data["confidence"],
            "explanation": "Explication correcte.",
        }


class CrashingTask(TernaryEvalTask):
    """Model the crashing task dependency used by these scenarios."""

    name = "crashing"

    async def execute(
        self,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> dict[str, Any]:
        """Simulate task execution for the scenario.

        Args:
            case: Input and expected data for this evaluation case.
            prompt_template: Replacement prompt used by the scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        raise RuntimeError("Erreur volontaire")


class MixedTask(TernaryEvalTask):
    """Model the mixed task dependency used by these scenarios."""

    name = "mixed"

    async def execute(
        self,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> dict[str, Any]:
        """Simulate task execution for the scenario.

        Args:
            case: Input and expected data for this evaluation case.
            prompt_template: Replacement prompt used by the scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        if case.id == "crash":
            raise RuntimeError("Erreur volontaire")

        return {
            "relevant": True,
            "confidence": "high",
            "explanation": "Réponse correcte.",
        }


class InvalidConfidenceTask(TernaryEvalTask):
    """Model the invalid confidence task dependency used by these scenarios."""

    name = "invalid_confidence"

    async def execute(
        self,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> dict[str, Any]:
        """Simulate task execution for the scenario.

        Args:
            case: Input and expected data for this evaluation case.
            prompt_template: Replacement prompt used by the scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        return {
            "relevant": True,
            "confidence": "certain",
            "explanation": "Réponse.",
        }


class CancelledTask(TernaryEvalTask):
    """Model the cancelled task dependency used by these scenarios."""

    name = "cancelled"

    async def execute(
        self,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> dict[str, Any]:
        """Simulate task execution for the scenario.

        Args:
            case: Input and expected data for this evaluation case.
            prompt_template: Replacement prompt used by the scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        raise asyncio.CancelledError


class PromptAwareTask(TernaryEvalTask):
    """Model the prompt aware task dependency used by these scenarios."""

    name = "prompt_aware"

    def __init__(self):
        """Initialize the prompt aware task test double with the supplied state."""
        self.received_prompt: str | None = None

    async def execute(
        self,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> dict[str, Any]:
        """Simulate task execution for the scenario.

        Args:
            case: Input and expected data for this evaluation case.
            prompt_template: Replacement prompt used by the scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        self.received_prompt = prompt_template

        return {
            "relevant": True,
            "confidence": "high",
            "explanation": "Réponse correcte.",
        }


class ConcurrencyTask(TernaryEvalTask):
    """Model the concurrency task dependency used by these scenarios."""

    name = "concurrency"

    def __init__(self):
        """Initialize the concurrency task test double with the supplied state."""
        self.active = 0
        self.max_active = 0

    async def execute(
        self,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> dict[str, Any]:
        """Simulate task execution for the scenario.

        Args:
            case: Input and expected data for this evaluation case.
            prompt_template: Replacement prompt used by the scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        self.active += 1

        self.max_active = max(
            self.max_active,
            self.active,
        )

        await asyncio.sleep(0.03)

        self.active -= 1

        return {
            "relevant": True,
            "confidence": "high",
            "explanation": "Correct.",
        }


def test_runner_marks_correct_answer_as_correct():
    """Verify that runner marks correct answer as correct."""
    runner = EvalRunner()

    case = create_case(
        "correct",
        actual=True,
        expected=True,
        confidence="high",
    )

    result = asyncio.run(
        runner.run_one(
            task=RelevantTask(),
            case=case,
        )
    )

    assert result.status == EvalStatus.CORRECT

    assert result.decision_score == 100.0

    assert result.expected_decision is True
    assert result.actual_decision is True

    assert result.confidence == "high"

    assert result.error_type is None
    assert result.error_message is None


def test_runner_marks_wrong_answer_as_incorrect():
    """Verify that runner marks wrong answer as incorrect."""
    runner = EvalRunner()

    case = create_case(
        "incorrect",
        actual=False,
        expected=True,
        confidence="high",
    )

    result = asyncio.run(
        runner.run_one(
            task=RelevantTask(),
            case=case,
        )
    )

    assert result.status == EvalStatus.INCORRECT

    assert result.decision_score == 0.0

    assert "wrong_verdict" in result.decision_issues

    assert "critical_confidence_error" in result.decision_issues


def test_runner_uses_confidence_in_score():
    """Verify that runner uses confidence in score."""
    runner = EvalRunner()

    case = create_case(
        "low-confidence",
        actual=True,
        expected=True,
        confidence="low",
    )

    result = asyncio.run(
        runner.run_one(
            task=RelevantTask(),
            case=case,
        )
    )

    assert result.status == EvalStatus.CORRECT

    assert result.decision_score == 75.0

    assert "unnecessary_low_confidence" in result.decision_issues


def test_runner_converts_exception_to_error():
    """Verify that runner converts exception to error."""
    runner = EvalRunner()

    case = create_case(
        "crash",
        actual=True,
        expected=True,
    )

    result = asyncio.run(
        runner.run_one(
            task=CrashingTask(),
            case=case,
        )
    )

    assert result.status == EvalStatus.ERROR

    assert result.decision_score == 0.0

    assert result.actual is None

    assert result.error_type == "RuntimeError"

    assert result.error_message == "Erreur volontaire"


def test_runner_continues_after_case_error():
    """Verify the runner continues after case error scenario."""
    runner = EvalRunner()

    cases = [
        create_case(
            "crash",
            actual=True,
            expected=True,
        ),
        create_case(
            "passing",
            actual=True,
            expected=True,
        ),
    ]

    results = asyncio.run(
        runner.run(
            task=MixedTask(),
            cases=cases,
        )
    )

    assert len(results) == 2

    assert results[0].status == EvalStatus.ERROR

    assert results[1].status == EvalStatus.CORRECT

    assert results[1].decision_score == 100.0


def test_runner_converts_invalid_confidence_to_error():
    """Verify that runner converts invalid confidence to error."""
    runner = EvalRunner()

    case = create_case(
        "invalid-confidence",
        actual=True,
        expected=True,
    )

    result = asyncio.run(
        runner.run_one(
            task=InvalidConfidenceTask(),
            case=case,
        )
    )

    assert result.status == EvalStatus.ERROR

    assert result.error_type == "ValueError"


def test_runner_preserves_cancelled_error():
    """Verify that runner preserves cancelled error."""
    runner = EvalRunner()

    case = create_case(
        "cancelled",
        actual=True,
        expected=True,
    )

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(
            runner.run_one(
                task=CancelledTask(),
                case=case,
            )
        )


def test_runner_forwards_prompt_template_to_task():
    """Verify that runner forwards prompt template to task."""
    runner = EvalRunner()

    task = PromptAwareTask()

    case = create_case(
        "prompt-case",
        actual=True,
        expected=True,
    )

    candidate_prompt = "Ceci est un prompt candidat."

    result = asyncio.run(
        runner.run_one(
            task=task,
            case=case,
            prompt_template=candidate_prompt,
        )
    )

    assert task.received_prompt == candidate_prompt

    assert result.status == EvalStatus.CORRECT


def test_runner_uses_no_alternative_prompt_by_default():
    """Verify that runner uses no alternative prompt by default."""
    runner = EvalRunner()

    task = PromptAwareTask()

    case = create_case(
        "default-prompt",
        actual=True,
        expected=True,
    )

    asyncio.run(
        runner.run_one(
            task=task,
            case=case,
        )
    )

    assert task.received_prompt is None


def test_runner_limits_parallel_execution():
    """Verify the runner limits parallel execution scenario."""
    runner = EvalRunner(max_concurrency=3)

    task = ConcurrencyTask()

    cases = [
        create_case(
            f"case_{index}",
            actual=True,
            expected=True,
        )
        for index in range(10)
    ]

    results = asyncio.run(
        runner.run(
            task=task,
            cases=cases,
        )
    )

    assert len(results) == 10

    assert task.max_active <= 3

    assert task.max_active >= 2


def test_runner_rejects_invalid_concurrency():
    """Verify that runner rejects invalid concurrency."""
    with pytest.raises(
        ValueError,
        match="max_concurrency",
    ):
        EvalRunner(max_concurrency=0)
