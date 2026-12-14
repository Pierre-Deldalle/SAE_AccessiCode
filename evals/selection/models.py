from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class RankedPromptCandidate:
    """Présente le rang, l’admissibilité et les métriques d’un candidat dans la sélection.

    Attributes:
        rank: Entier associé à « rank ».
        name: Texte associé à « name ».
        prompt_path: Chemin local associé à « prompt path ».
        eligible: Booléen associé à « eligible ».
        reasons: Donnée « reasons » utilisée par ce traitement.
        validation_accuracy: Nombre associé à « validation accuracy ».
        validation_accuracy_delta: Nombre associé à « validation accuracy delta ».
        validation_score: Nombre associé à « validation score ».
        validation_score_delta: Nombre associé à « validation score delta ».
        validation_critical_errors: Entier associé à « validation critical errors ».
        validation_critical_errors_delta: Entier associé à « validation critical errors delta ».
        validation_improvements: Entier associé à « validation improvements ».
        validation_regressions: Entier associé à « validation regressions ».
        train_accuracy: Nombre associé à « train accuracy ».
        train_accuracy_delta: Nombre associé à « train accuracy delta ».
        train_score: Nombre associé à « train score ».
        train_score_delta: Nombre associé à « train score delta ».
        train_regressions: Entier associé à « train regressions ».
    """

    rank: int
    name: str
    prompt_path: Path

    eligible: bool
    reasons: tuple[str, ...]

    validation_accuracy: float
    validation_accuracy_delta: float

    validation_score: float
    validation_score_delta: float

    validation_critical_errors: int
    validation_critical_errors_delta: int

    validation_improvements: int
    validation_regressions: int

    train_accuracy: float
    train_accuracy_delta: float

    train_score: float
    train_score_delta: float

    train_regressions: int


@dataclass(frozen=True, slots=True)
class PromptSelectionResult:
    """Décrit le choix de garder la production ou de recommander un candidat, avec le classement.

    Attributes:
        recommended_candidate: Donnée « recommended candidate » utilisée par ce traitement.
        keep_production: Booléen associé à « keep production ».
        ranking: Donnée « ranking » utilisée par ce traitement.
        summary: Résumé destiné à la synthèse ou au détail de l’audit.
    """

    recommended_candidate: RankedPromptCandidate | None

    keep_production: bool

    ranking: tuple[RankedPromptCandidate, ...]

    summary: str
