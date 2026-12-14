from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from accessi_code.ai.schemas import AIConfidence


class EvalStatus(str, Enum):
    """
    Statut d'un cas d'évaluation IA.

    Ces statuts sont volontairement différents des statuts RGAA.
    """

    CORRECT = "correct"
    INCORRECT = "incorrect"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class EvalGrade:
    """Note d'une réponse, produite selon le contrat de la tâche."""

    correct: bool
    score: float
    actual_decision: Any
    confidence: AIConfidence | None = None
    decision_issues: tuple[str, ...] = ()
    integrity_score: float | None = None
    integrity_issues: tuple[str, ...] = ()
    critical_error: bool = False


@dataclass(slots=True)
class EvalResult:
    """
    Résultat de l'exécution d'un cas d'évaluation IA.
    """

    task_name: str
    case_id: str
    status: EvalStatus

    expected: dict[str, Any]
    actual: dict[str, Any] | None

    expected_decision: Any
    actual_decision: Any

    confidence: AIConfidence | None

    decision_score: float
    decision_issues: tuple[str, ...] = ()

    integrity_score: float | None = None
    integrity_issues: tuple[str, ...] = ()

    error_type: str | None = None
    error_message: str | None = None

    uses_ternary_decision: bool = True
    critical_error: bool = False
    suggestion_grades: dict[int, str] = field(default_factory=dict)

    @property
    def is_critical(self) -> bool:
        """Indique si le cas présente une erreur critique pour la tâche.

        Returns:
            Vrai si la condition décrite est satisfaite, faux sinon.
        """
        return self.critical_error or (
            self.uses_ternary_decision and "critical_confidence_error" in self.decision_issues
        )
