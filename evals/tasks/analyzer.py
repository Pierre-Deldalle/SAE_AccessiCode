from collections.abc import Awaitable, Callable
from statistics import mean
from string import Formatter
from typing import Any

from evals.models.case import EvalCase
from evals.models.result import EvalGrade
from evals.tasks.base import EvalTask, TernaryEvalTask
from evals.tasks.spec import PromptOptimizationSpec

Executor = Callable[[EvalCase, str | None], Awaitable[dict[str, Any]]]


class AnalyzerTask(EvalTask):
    """Relie un gabarit de production à l'appel de son analyseur."""

    def __init__(
        self,
        name: str,
        template: str,
        description: str,
        output_contract: str,
        rules: str,
        execute_case: Executor,
    ) -> None:
        """Initialise les données et dépendances de AnalyzerTask.

        Args:
            name: Texte associé à « name ».
            template: Gabarit contenant les variables remplacées lors de l’appel.
            description: Description à interpréter ou à associer au résultat.
            output_contract: Texte associé à « output contract ».
            rules: Texte associé à « rules ».
            execute_case: Fonction asynchrone qui appelle l’analyseur pour un cas.
        """
        self.name = name
        self.production_prompt_template = template
        variables = tuple(dict.fromkeys(field for _, field, _, _ in Formatter().parse(template) if field is not None))
        self.optimization_spec = PromptOptimizationSpec(
            description=description,
            required_variables=variables,
            output_contract=output_contract,
            rules=rules,
            candidate_strategies=(
                "Réduis les erreurs de décision en préservant les cas correctement traités.",
                "Clarifie les cas ambigus et les preuves nécessaires avant de conclure.",
                "Précise le format et les champs attendus pour éviter les réponses incomplètes ou incohérentes.",
            ),
            balance_case_categories=True,
        )
        self.execute_case = execute_case

    async def execute(self, case: EvalCase, *, prompt_template: str | None = None) -> dict[str, Any]:
        """Exécute l’analyse du cas avec le gabarit sélectionné.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        return await self.execute_case(case, prompt_template)


class SingleDecisionTask(TernaryEvalTask, AnalyzerTask):
    """Adapte un analyseur dont la sortie principale est un verdict ternaire."""

    def __init__(self, *args, decision_key: str = "relevant", **kwargs):
        """Initialise les données et dépendances de SingleDecisionTask.

        Args:
            *args: Arguments positionnels transmis au constructeur parent.
            decision_key: Clé de la réponse contenant le verdict principal.
            **kwargs: Arguments nommés transmis au constructeur parent.
        """
        super().__init__(*args, **kwargs)
        self.decision_key = decision_key


class DecisionFieldsTask(AnalyzerTask):
    """Note plusieurs décisions ternaires, pour un élément ou un lot entier."""

    def __init__(
        self, *args, fields: tuple[str, ...], batched: bool = False, text_fields: tuple[str, ...] = (), **kwargs
    ):
        """Initialise les données et dépendances de DecisionFieldsTask.

        Args:
            *args: Arguments positionnels transmis au constructeur parent.
            fields: Noms des champs décisionnels à noter.
            batched: Indique si le cas contient un lot d’éléments.
            text_fields: Noms des champs textuels comparés aux annotations.
            **kwargs: Arguments nommés transmis au constructeur parent.
        """
        super().__init__(*args, **kwargs)
        self.fields = fields
        self.batched = batched
        self.text_fields = text_fields

    def get_expected_decision(self, case: EvalCase) -> Any:
        """Extrait l’attendu du cas dans le format utilisé par le correcteur.

        Args:
            case: Cas contenant les entrées et le résultat attendu.

        Returns:
            Attendu dans le format de notation de la tâche.
        """
        entries = case.expected.get("items") if self.batched else [case.expected]
        if (
            not isinstance(entries, list)
            or not entries
            or (self.batched and len(entries) != len(case.input_data["items"]))
        ):
            raise ValueError(f"{case.id} : un attendu est requis pour chaque élément à évaluer.")
        expected = []
        for entry in entries:
            if not isinstance(entry, dict) or not set(self.fields) <= entry.keys() <= set(
                self.fields + self.text_fields + ("suggestion",)
            ):
                raise ValueError(f"{case.id} : champs attendus {self.fields}.")
            for field in self.fields:
                TernaryEvalTask._validate_decision(entry[field], field_name=f"expected.{field}")
            for field in self.text_fields:
                if field in entry and not isinstance(entry[field], str):
                    raise ValueError(f"{case.id} : expected.{field} doit être une chaîne.")
            expected.append({field: value for field, value in entry.items() if field != "suggestion"})
        return expected if self.batched else expected[0]

    def grade_response(self, expected: Any, actual: dict[str, Any]) -> EvalGrade:
        """Note les décisions attendues pour chaque élément et repère les réponses de lot manquantes.

        Args:
            expected: Référence annotée ou résultat que le scénario doit obtenir.
            actual: Réponse effectivement obtenue après l’appel à l’analyseur.

        Returns:
            Note et diagnostics établis à partir du résultat du modèle.

        Raises:
            ValueError: Nombre de réponses différent du nombre d'éléments soumis.
        """
        expected_items = expected if self.batched else [expected]
        actual_items = actual["items"] if self.batched else [actual]
        if len(actual_items) != len(expected_items):
            raise ValueError("Nombre de réponses différent du nombre d'éléments soumis.")

        scores: list[float] = []
        decisions = []
        issues: set[str] = set()
        integrity_scores: list[float] = []
        integrity_issues: set[str] = set()
        correct = True
        for expected_item, actual_item in zip(expected_items, actual_items, strict=True):
            decision = {field: actual_item[field] for field in expected_item}
            decisions.append({"decision": decision, "confidence": actual_item["confidence"]})
            explanation = actual_item.get("explanation", "")
            if explanation.startswith(("L'élément est absent de la réponse", "Réponse de l'IA mal formée")):
                # L'analyseur remplace un élément manquant par une abstention de repli.
                issues.add("missing_or_invalid_batch_item")
                scores.extend([0.0] * len(expected_item))
                correct = False
            else:
                for field in self.fields:
                    grade = TernaryEvalTask.decision_grader.grade(
                        expected=expected_item[field], actual=decision[field], confidence=actual_item["confidence"]
                    )
                    scores.append(grade.score)
                    issues.update(grade.issues)
                    correct &= grade.correct
                for field in self.text_fields:
                    if field not in expected_item:
                        continue
                    actual_text = " ".join(decision[field].split()).casefold()
                    expected_text = " ".join(expected_item[field].split()).casefold()
                    matches = actual_text == expected_text
                    scores.append(100.0 if matches else 0.0)
                    if not matches:
                        issues.add(f"incorrect_{field}")
                        correct = False
            integrity = TernaryEvalTask.integrity_grader.grade(actual_item)
            integrity_scores.append(integrity.score)
            integrity_issues.update(integrity.issues)

        return EvalGrade(
            correct=correct,
            score=mean(scores),
            actual_decision=decisions if self.batched else decisions[0]["decision"],
            confidence=None if self.batched else actual["confidence"],
            decision_issues=tuple(sorted(issues)),
            integrity_score=mean(integrity_scores),
            integrity_issues=tuple(sorted(integrity_issues)),
            critical_error="critical_confidence_error" in issues,
        )
