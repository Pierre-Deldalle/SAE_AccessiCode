from typing import Any

import pytest

from evals.models.case import EvalCase
from evals.tasks.base import TernaryEvalTask
from evals.tasks.registry import EvalTaskRegistry


class FakeEvalTask(TernaryEvalTask):
    """Model the eval task dependency used by these scenarios."""

    name = "fake"

    async def execute(
        self,
        case: EvalCase,
    ) -> dict[str, Any]:
        """Simulate task execution for the scenario.

        Args:
            case: Input and expected data for this evaluation case.

        Returns:
            The result or test double prepared for the scenario.
        """
        return {
            "relevant": True,
            "confidence": "high",
        }


def test_registry_can_register_and_get_task():
    """Verify the registry can register and get task scenario."""
    task = FakeEvalTask()

    registry = EvalTaskRegistry()

    registry.register(task)

    assert registry.get("fake") is task
    assert registry.names() == ["fake"]


def test_registry_accepts_tasks_during_initialization():
    """Verify that registry accepts tasks during initialization."""
    task = FakeEvalTask()

    registry = EvalTaskRegistry(
        [
            task,
        ]
    )

    assert registry.get("fake") is task


def test_registry_rejects_duplicate_task():
    """Verify that registry rejects duplicate task."""
    registry = EvalTaskRegistry(
        [
            FakeEvalTask(),
        ]
    )

    with pytest.raises(
        ValueError,
        match="déjà enregistrée",
    ):
        registry.register(
            FakeEvalTask(),
        )


def test_registry_rejects_unknown_task():
    """Verify that registry rejects unknown task."""
    registry = EvalTaskRegistry(
        [
            FakeEvalTask(),
        ]
    )

    with pytest.raises(
        KeyError,
        match="Tâche d'évaluation inconnue",
    ):
        registry.get("unknown")


def test_registry_lists_available_task_in_unknown_task_error():
    """Verify that registry lists available task in unknown task error."""
    registry = EvalTaskRegistry(
        [
            FakeEvalTask(),
        ]
    )

    with pytest.raises(KeyError) as error:
        registry.get("unknown")

    assert "fake" in str(error.value)


def test_registry_rejects_object_that_is_not_eval_task():
    """Verify that registry rejects object that is not eval task."""
    registry = EvalTaskRegistry()

    with pytest.raises(TypeError):
        registry.register(object())
