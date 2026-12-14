from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from accessi_code.ai.schemas import AIConfidence
from evals.graders.decision import DecisionGrader
from evals.graders.response_integrity import ResponseIntegrityGrader
from evals.models.case import EvalCase
from evals.models.result import EvalGrade
from evals.prompts.templates import validate_prompt_template
from evals.tasks.spec import PromptOptimizationSpec


class EvalTask(ABC):
    name: ClassVar[str]
    uses_ternary_decision: ClassVar[bool] = False
    production_prompt_template: ClassVar[str | None] = None
    optimization_spec: ClassVar[PromptOptimizationSpec | None] = None

    @abstractmethod
    async def execute(
        self,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> dict[str, Any]:
        raise NotImplementedError

    def get_production_prompt_template(self) -> str:
        prompt = self.production_prompt_template

        if prompt is None or not prompt.strip():
            raise RuntimeError(f"La tâche {self.name!r} ne déclare pas de prompt de production.")

        return prompt

    def validate_prompt_template(
        self,
        prompt_template: str,
    ) -> None:
        spec = self.get_optimization_spec()
        validate_prompt_template(prompt_template, spec.required_variables, task_name=self.name)

    def get_optimization_spec(self) -> PromptOptimizationSpec:
        if self.optimization_spec is None:
            raise RuntimeError(f"La tâche {self.name!r} ne déclare pas de contrat d'optimisation.")
        return self.optimization_spec

    def format_case_for_optimization(self, case: EvalCase) -> dict[str, Any]:
        """Extrait les entrées JSON utiles au modèle qui optimise le prompt."""
        return case.input_data

    @staticmethod
    def _get_string(case: EvalCase, key: str) -> str:
        if key not in case.input_data:
            raise ValueError(f"Le cas {case.id!r} ne possède pas le champ d'entrée {key!r}.")

        value = case.input_data[key]
        if not isinstance(value, str):
            raise ValueError(f"Le champ {key!r} du cas {case.id!r} doit être une chaîne.")
        return value

    def get_expected_decision(self, case: EvalCase) -> Any:
        return case.expected

    @abstractmethod
    def grade_response(self, expected: Any, actual: dict[str, Any]) -> EvalGrade:
        raise NotImplementedError


class TernaryEvalTask(EvalTask):
    """Tâche notée sur un verdict true, false ou null et sa confiance."""

    uses_ternary_decision = True
    decision_key: ClassVar[str] = "relevant"
    confidence_key: ClassVar[str] = "confidence"
    decision_grader: ClassVar[DecisionGrader] = DecisionGrader()
    integrity_grader: ClassVar[ResponseIntegrityGrader] = ResponseIntegrityGrader()

    def grade_response(self, expected: bool | None, actual: dict[str, Any]) -> EvalGrade:
        actual_decision = self.get_actual_decision(actual)
        confidence = self.get_confidence(actual)
        decision_grade = self.decision_grader.grade(expected=expected, actual=actual_decision, confidence=confidence)
        integrity_grade = self.integrity_grader.grade(actual)
        return EvalGrade(
            correct=decision_grade.correct,
            score=decision_grade.score,
            actual_decision=actual_decision,
            confidence=confidence,
            decision_issues=decision_grade.issues,
            integrity_score=integrity_grade.score,
            integrity_issues=integrity_grade.issues,
        )

    def get_expected_decision(
        self,
        case: EvalCase,
    ) -> bool | None:
        if self.decision_key not in case.expected:
            raise ValueError(f"Le cas {case.id!r} ne possède pas de valeur attendue pour {self.decision_key!r}.")

        value = case.expected[self.decision_key]

        self._validate_decision(
            value,
            field_name=f"expected.{self.decision_key}",
        )

        return value

    def get_actual_decision(
        self,
        actual: dict[str, Any],
    ) -> bool | None:
        if self.decision_key not in actual:
            raise ValueError(f"La réponse IA ne possède pas le champ {self.decision_key!r}.")

        value = actual[self.decision_key]

        self._validate_decision(
            value,
            field_name=self.decision_key,
        )

        return value

    def get_confidence(
        self,
        actual: dict[str, Any],
    ) -> AIConfidence:
        value = actual.get(self.confidence_key)

        if value not in {
            "low",
            "medium",
            "high",
        }:
            raise ValueError("La réponse IA doit contenir une confidence 'low', 'medium' ou 'high'.")

        return value

    @staticmethod
    def _validate_decision(
        value: Any,
        *,
        field_name: str,
    ) -> None:
        if value is not True and value is not False and value is not None:
            raise ValueError(f"{field_name} doit être true, false ou null.")
