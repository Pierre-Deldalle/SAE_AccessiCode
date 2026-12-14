from __future__ import annotations

from collections.abc import Callable
from typing import Any

from evals.models.case import EvalCase
from evals.models.report import EvalReport
from evals.models.result import (
    EvalResult,
    EvalStatus,
)


class OptimizationContextBuilder:
    """Prépare les exemples TRAIN et les métriques présentés au générateur de prompts."""

    def __init__(
        self,
        *,
        max_problem_cases: int = 12,
        max_anchor_cases: int = 3,
    ):
        """Initialise les données et dépendances de OptimizationContextBuilder.

        Args:
            max_problem_cases: Nombre maximal d’erreurs à communiquer au générateur.
            max_anchor_cases: Nombre maximal d’exemples réussis à préserver.

        Raises:
            ValueError: max_problem_cases doit être supérieur ou égal à 1.
        """
        if max_problem_cases < 1:
            raise ValueError("max_problem_cases doit être supérieur ou égal à 1.")

        if max_anchor_cases < 0:
            raise ValueError("max_anchor_cases doit être supérieur ou égal à 0.")

        self.max_problem_cases = max_problem_cases

        self.max_anchor_cases = max_anchor_cases

    def build(
        self,
        *,
        task_name: str,
        production_prompt: str,
        cases: list[EvalCase],
        results: list[EvalResult],
        report: EvalReport,
        format_case_input: Callable[[EvalCase], dict[str, Any]] | None = None,
        balance_case_categories: bool = False,
    ) -> dict[str, Any]:
        """Compose le contexte du générateur avec les erreurs et les comportements à préserver sur TRAIN.

        Args:
            task_name: Nom de la tâche dans le registre d’évaluation.
            production_prompt: Gabarit actuellement utilisé en production et servant de référence.
            cases: Cas d’évaluation à traiter dans l’ordre fourni.
            results: Résultats individuels de la campagne.
            report: Rapport contenant la synthèse des résultats.
            format_case_input: Fonction facultative de mise en forme des données du cas.
            balance_case_categories: Active la répartition des exemples entre catégories de cas.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        cases_by_id = {case.id: case for case in cases}

        usable_results = [
            result for result in results if (result.status is not EvalStatus.ERROR and result.case_id in cases_by_id)
        ]

        problematic_results = [
            result
            for result in usable_results
            if result.status is EvalStatus.INCORRECT
            or result.is_critical
            or result.decision_issues
            or result.integrity_issues
            or any(grade not in {"correct", "abstained"} for grade in result.suggestion_grades.values())
        ]

        problematic_results.sort(key=self._problem_priority)

        protected_results = [
            result
            for result in usable_results
            if (
                result.status is EvalStatus.CORRECT
                and result.decision_score == 100.0
                and not result.is_critical
                and not result.decision_issues
                and not result.integrity_issues
                and all(grade in {"correct", "abstained"} for grade in result.suggestion_grades.values())
            )
        ]
        if balance_case_categories:
            problematic_results = self._balance_categories(problematic_results, cases_by_id)
            protected_results = self._balance_categories(protected_results, cases_by_id)

        problematic_cases = [
            self._serialize_case(
                cases_by_id[result.case_id],
                result,
                format_case_input,
            )
            for result in self._select_examples(problematic_results, self.max_problem_cases)
        ]

        protected_examples = [
            self._serialize_case(
                cases_by_id[result.case_id],
                result,
                format_case_input,
            )
            for result in self._select_examples(protected_results, self.max_anchor_cases)
        ]

        metrics: dict[str, Any] = {
            "accuracy": report.accuracy,
            "average_decision_score": report.average_decision_score,
            "critical_errors": report.critical_errors,
        }
        if report.uses_ternary_decision:
            metrics.update(
                forced_verdicts=report.forced_verdicts,
                unnecessary_abstentions=report.unnecessary_abstentions,
                unnecessary_low_confidence=report.unnecessary_low_confidence,
                true_accuracy=self._ratio(report.true_correct, report.true_total),
                false_accuracy=self._ratio(report.false_correct, report.false_total),
                null_accuracy=self._ratio(report.null_correct, report.null_total),
            )
        else:
            metrics["decision_issue_counts"] = report.decision_issue_counts
        if report.suggestion_counts:
            metrics["suggestion_counts"] = report.suggestion_counts

        return {
            "task": task_name,
            "production_prompt": (production_prompt),
            "baseline_metrics": metrics,
            "problematic_cases": (problematic_cases),
            "protected_examples": (protected_examples),
        }

    @staticmethod
    def _select_examples(results: list[EvalResult], limit: int) -> list[EvalResult]:
        """Sélectionne les exemples dans la limite fixée, en préservant un exemple de correction annotée lorsque
        possible.

        Args:
            results: Résultats individuels de la campagne.
            limit: Nombre maximal d’éléments ou de caractères à conserver.

        Returns:
            Liste des résultats d’évaluation qui correspondent aux données soumises.
        """
        selected = results[:limit]
        # Un exemple de correction peut être noyé parmi les verdicts et les abstentions.
        for result in results:
            items = result.expected.get("items", [result.expected])
            if any(item.get("suggestion") for item in items):
                if selected and result not in selected:
                    selected[-1] = result
                break
        return selected

    @staticmethod
    def _balance_categories(results: list[EvalResult], cases: dict[str, EvalCase]) -> list[EvalResult]:
        """Place un exemple de chaque catégorie en tête de la sélection.

        Args:
            results: Résultats individuels de la campagne.
            cases: Cas d’évaluation à traiter dans l’ordre fourni.

        Returns:
            Liste des résultats d’évaluation qui correspondent aux données soumises.
        """
        first_by_category: list[EvalResult] = []
        remaining: list[EvalResult] = []
        seen: set[str] = set()
        for result in results:
            category = cases[result.case_id].metadata.get("category")
            if not isinstance(category, str) or category in seen:
                remaining.append(result)
                continue
            seen.add(category)
            first_by_category.append(result)
        return first_by_category + remaining

    @staticmethod
    def _problem_priority(
        result: EvalResult,
    ) -> tuple[int, str]:
        """Classe les cas problématiques par gravité et identifiant.

        Args:
            result: Résultat de l’exécution à présenter ou à exploiter.

        Returns:
            Clé de tri composée de la gravité et de l’identifiant du cas.
        """
        if result.is_critical:
            priority = 0

        elif result.status is EvalStatus.INCORRECT:
            priority = 1

        elif result.decision_issues:
            priority = 2

        elif result.integrity_issues or result.suggestion_grades:
            priority = 3

        else:
            priority = 4

        return (
            priority,
            result.case_id,
        )

    @staticmethod
    def _serialize_case(
        case: EvalCase,
        result: EvalResult,
        format_case_input: Callable[[EvalCase], dict[str, Any]] | None,
    ) -> dict[str, Any]:
        """Prépare les entrées, les décisions et les corrections annotées d’un cas pour le générateur.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            result: Résultat de l’exécution à présenter ou à exploiter.
            format_case_input: Fonction facultative de mise en forme des données du cas.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        inputs = case.input_data if format_case_input is None else format_case_input(case)
        serialized: dict[str, Any] = {
            "input": OptimizationContextBuilder._sanitize_input(inputs),
            "expected": (result.expected_decision),
            "actual": (result.actual_decision),
            "confidence": (result.confidence),
            "decision_score": (result.decision_score),
            "decision_issues": list(result.decision_issues),
            "integrity_issues": list(result.integrity_issues),
        }

        category = case.metadata.get("category")

        if category is not None:
            serialized["category"] = category
        if result.suggestion_grades and result.actual is not None:
            expected_items = case.expected.get("items", [case.expected])
            actual_items = result.actual.get("items", [result.actual])
            serialized["suggestions"] = [
                {
                    "item_index": index,
                    "expected": expected_items[index]["suggestion"],
                    "actual": OptimizationContextBuilder._sanitize_input(
                        actual_items[index].get("suggestion") if index < len(actual_items) else None
                    ),
                    "grade": grade,
                }
                for index, grade in result.suggestion_grades.items()
            ]

        return serialized

    @staticmethod
    def _sanitize_input(value: Any) -> Any:
        """Borne les chaînes contenues dans les entrées JSON transmises à l’optimiseur.

        Args:
            value: Valeur à normaliser, valider ou convertir.

        Returns:
            Résultat produit pour les données fournies.
        """
        if isinstance(value, str):
            return OptimizationContextBuilder._truncate(value, 700)
        if isinstance(value, dict):
            return {key: OptimizationContextBuilder._sanitize_input(item) for key, item in value.items()}
        if isinstance(value, list):
            return [OptimizationContextBuilder._sanitize_input(item) for item in value]
        return value

    @staticmethod
    def _truncate(
        value: str,
        limit: int,
    ) -> str:
        """Raccourcit la chaîne à la limite indiquée et signale la coupure.

        Args:
            value: Valeur à normaliser, valider ou convertir.
            limit: Nombre maximal d’éléments ou de caractères à conserver.

        Returns:
            Texte prêt à être utilisé par l’appelant.
        """
        if len(value) <= limit:
            return value

        return value[:limit] + "..."

    @staticmethod
    def _ratio(
        correct: int,
        total: int,
    ) -> float | None:
        """Calcule la proportion, avec une valeur indéfinie lorsque le dénominateur est nul.

        Args:
            correct: Entier associé à « correct ».
            total: Nombre total d’éléments pris en compte.

        Returns:
            Quotient, ou None si le total est nul.
        """
        if total == 0:
            return None

        return correct / total
