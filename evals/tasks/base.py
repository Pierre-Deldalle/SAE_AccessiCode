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
    """Définit le contrat d’exécution, de validation du prompt et de notation d’une tâche d’évaluation."""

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
        """Exécute l’analyse du cas avec le gabarit sélectionné.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        raise NotImplementedError

    def get_production_prompt_template(self) -> str:
        """Retourne le gabarit de référence déclaré pour la tâche."""
        prompt = self.production_prompt_template

        if prompt is None or not prompt.strip():
            raise RuntimeError(f"La tâche {self.name!r} ne déclare pas de prompt de production.")

        return prompt

    def validate_prompt_template(
        self,
        prompt_template: str,
    ) -> None:
        """Vérifie que le gabarit respecte les variables du contrat d’optimisation.

        Args:
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.
        """
        spec = self.get_optimization_spec()
        validate_prompt_template(prompt_template, spec.required_variables, task_name=self.name)

    def get_optimization_spec(self) -> PromptOptimizationSpec:
        """Expose les contraintes à communiquer au générateur de prompts.

        Returns:
            Valeur trouvée à partir des paramètres fournis.
        """
        if self.optimization_spec is None:
            raise RuntimeError(f"La tâche {self.name!r} ne déclare pas de contrat d'optimisation.")
        return self.optimization_spec

    def format_case_for_optimization(self, case: EvalCase) -> dict[str, Any]:
        """Extrait les entrées JSON utiles au modèle qui optimise le prompt."""
        return case.input_data

    @staticmethod
    def _get_string(case: EvalCase, key: str) -> str:
        """Lit un champ d’entrée textuel et signale un champ manquant ou de type inattendu.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            key: Clé qui identifie l’entrée.
        """
        if key not in case.input_data:
            raise ValueError(f"Le cas {case.id!r} ne possède pas le champ d'entrée {key!r}.")

        value = case.input_data[key]
        if not isinstance(value, str):
            raise ValueError(f"Le champ {key!r} du cas {case.id!r} doit être une chaîne.")
        return value

    def get_expected_decision(self, case: EvalCase) -> Any:
        """Extrait l’attendu du cas dans le format utilisé par le correcteur.

        Args:
            case: Cas contenant les entrées et le résultat attendu.

        Returns:
            Attendu dans le format de notation de la tâche.
        """
        return case.expected

    @abstractmethod
    def grade_response(self, expected: Any, actual: dict[str, Any]) -> EvalGrade:
        """Évalue la décision et l’intégrité de la réponse selon le contrat de la tâche.

        Args:
            expected: Référence annotée ou résultat que le scénario doit obtenir.
            actual: Réponse effectivement obtenue après l’appel à l’analyseur.

        Returns:
            Note et diagnostics établis à partir du résultat du modèle.
        """
        raise NotImplementedError


class TernaryEvalTask(EvalTask):
    """Tâche notée sur un verdict true, false ou null et sa confiance."""

    uses_ternary_decision = True
    decision_key: ClassVar[str] = "relevant"
    confidence_key: ClassVar[str] = "confidence"
    decision_grader: ClassVar[DecisionGrader] = DecisionGrader()
    integrity_grader: ClassVar[ResponseIntegrityGrader] = ResponseIntegrityGrader()

    def grade_response(self, expected: bool | None, actual: dict[str, Any]) -> EvalGrade:
        """Évalue la décision et l’intégrité de la réponse selon le contrat de la tâche.

        Args:
            expected: Référence annotée ou résultat que le scénario doit obtenir.
            actual: Réponse effectivement obtenue après l’appel à l’analyseur.

        Returns:
            Note et diagnostics établis à partir du résultat du modèle.
        """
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
        """Extrait l’attendu du cas dans le format utilisé par le correcteur.

        Args:
            case: Cas contenant les entrées et le résultat attendu.

        Returns:
            Attendu dans le format de notation de la tâche.
        """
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
        """Extrait et valide le verdict ternaire rendu par l’analyseur.

        Args:
            actual: Réponse effectivement obtenue après l’appel à l’analyseur.

        Returns:
            Verdict vrai, faux ou indéterminé extrait de la réponse.
        """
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
        """Lit le niveau de confiance et contrôle qu’il est pris en charge.

        Args:
            actual: Réponse effectivement obtenue après l’appel à l’analyseur.

        Returns:
            Niveau de confiance lu dans la réponse.

        Raises:
            ValueError: La réponse IA doit contenir une confidence 'low', 'medium' ou 'high'.
        """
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
        """Vérifie que la décision vaut vrai, faux ou indéterminé.

        Args:
            value: Valeur à normaliser, valider ou convertir.
            field_name: Nom du champ utilisé pour identifier la valeur dans les diagnostics.
        """
        if value is not True and value is not False and value is not None:
            raise ValueError(f"{field_name} doit être true, false ou null.")
