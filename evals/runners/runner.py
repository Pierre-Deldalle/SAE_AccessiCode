from __future__ import annotations

import asyncio

from evals.graders.suggestion import grade_suggestions
from evals.models.case import EvalCase
from evals.models.result import (
    EvalResult,
    EvalStatus,
)
from evals.tasks.base import EvalTask


class EvalRunner:
    """
    Exécute un ensemble de cas sur une même fonctionnalité IA.
    """

    def __init__(
        self,
        *,
        max_concurrency: int = 1,
    ):
        """Initialise les données et dépendances de EvalRunner.

        Args:
            max_concurrency: Nombre maximal de cas exécutés simultanément.

        Raises:
            ValueError: max_concurrency doit être supérieur ou égal à 1.
        """
        if max_concurrency < 1:
            raise ValueError("max_concurrency doit être supérieur ou égal à 1.")

        self.max_concurrency = max_concurrency

    async def run(
        self,
        task: EvalTask,
        cases: list[EvalCase],
        *,
        prompt_template: str | None = None,
    ) -> list[EvalResult]:
        """Lance les cas avec une concurrence bornée et conserve l’ordre des entrées.

        Args:
            task: Tâche d’évaluation qui définit l’exécution et la notation des cas.
            cases: Cas d’évaluation à traiter dans l’ordre fourni.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Liste des résultats d’évaluation qui correspondent aux données soumises.
        """
        semaphore = asyncio.Semaphore(self.max_concurrency)

        async def run_limited(
            case: EvalCase,
        ) -> EvalResult:
            """Évalue un cas après avoir obtenu un créneau de concurrence.

            Args:
                case: Cas contenant les entrées et le résultat attendu.

            Returns:
                Résultat d’évaluation du cas.
            """
            async with semaphore:
                return await self.run_one(
                    task=task,
                    case=case,
                    prompt_template=(prompt_template),
                )

        results = await asyncio.gather(*(run_limited(case) for case in cases))

        return list(results)

    async def run_one(
        self,
        task: EvalTask,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> EvalResult:
        """Exécute un cas et renvoie ses notes, ou un résultat d’erreur si l’exécution échoue.

        Args:
            task: Tâche d’évaluation qui définit l’exécution et la notation des cas.
            case: Cas contenant les entrées et le résultat attendu.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Résultat de l’exécution du cas avec son verdict, ses notes ou son erreur.
        """
        expected_decision = None

        try:
            expected_decision = task.get_expected_decision(
                case,
            )

            actual = await task.execute(
                case,
                prompt_template=prompt_template,
            )

            grade = task.grade_response(expected_decision, actual)
            status = EvalStatus.CORRECT if grade.correct else EvalStatus.INCORRECT

            return EvalResult(
                task_name=task.name,
                case_id=case.id,
                status=status,
                expected=case.expected,
                actual=actual,
                expected_decision=expected_decision,
                actual_decision=grade.actual_decision,
                confidence=grade.confidence,
                decision_score=grade.score,
                decision_issues=grade.decision_issues,
                integrity_score=grade.integrity_score,
                integrity_issues=grade.integrity_issues,
                uses_ternary_decision=task.uses_ternary_decision,
                critical_error=grade.critical_error,
                suggestion_grades=grade_suggestions(case.expected, actual),
            )

        except asyncio.CancelledError:
            raise

        except Exception as error:
            return EvalResult(
                task_name=task.name,
                case_id=case.id,
                status=EvalStatus.ERROR,
                expected=case.expected,
                actual=None,
                expected_decision=expected_decision,
                actual_decision=None,
                confidence=None,
                decision_score=0.0,
                decision_issues=("evaluation_error",),
                integrity_score=None,
                integrity_issues=(),
                error_type=type(error).__name__,
                error_message=str(error),
                uses_ternary_decision=task.uses_ternary_decision,
            )
