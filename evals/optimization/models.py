from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from evals.models.comparison import PromptComparison
from evals.models.report import EvalReport


@dataclass(frozen=True, slots=True)
class GeneratedPromptCandidate:
    """Associe le nom et le gabarit d’un candidat à la justification de sa stratégie.

    Attributes:
        name: Texte associé à « name ».
        template: Gabarit contenant les variables remplacées lors de l’appel.
        rationale: Texte associé à « rationale ».
    """

    name: str
    template: str
    rationale: str


@dataclass(slots=True)
class CandidateEvaluation:
    """Rassemble les résultats TRAIN et VALIDATION d’un candidat et ses comparaisons avec la référence.

    Attributes:
        candidate: Donnée « candidate » utilisée par ce traitement.
        prompt_path: Chemin local associé à « prompt path ».
        train_report: Rapport agrégé associé à « train report ».
        train_comparison: Comparaison détaillée associé à « train comparison ».
        validation_report: Rapport agrégé associé à « validation report ».
        validation_comparison: Comparaison détaillée associé à « validation comparison ».
    """

    candidate: GeneratedPromptCandidate
    prompt_path: Path

    train_report: EvalReport
    train_comparison: PromptComparison

    validation_report: EvalReport
    validation_comparison: PromptComparison


@dataclass(slots=True)
class PromptOptimizationResult:
    """Rassemble les candidats, leurs évaluations et les rapports du prompt de production.

    Attributes:
        task_name: Nom de la tâche dans le registre d’évaluation.
        run_id: Identifiant de la campagne, fourni ou calculé par le stockage.
        output_directory: Chemin local associé à « output directory ».
        baseline_train_report: Rapport agrégé associé à « baseline train report ».
        baseline_validation_report: Rapport agrégé associé à « baseline validation report ».
        candidates: Variantes de prompt à tester ou éléments susceptibles de relever du contrôle.
    """

    task_name: str
    run_id: str
    output_directory: Path

    baseline_train_report: EvalReport
    baseline_validation_report: EvalReport

    candidates: list[CandidateEvaluation]


@dataclass(frozen=True, slots=True)
class CandidateRejection:
    """Conserve le nom d’un candidat et le motif de son rejet avant évaluation.

    Attributes:
        candidate_name: Nom d’affichage de la variante.
        reason: Motif utilisé pour expliquer une absence de verdict ou une action.
    """

    candidate_name: str
    reason: str
