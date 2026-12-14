from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TestStatus(str, Enum):
    # Statuts communs utilisés par tous les tests d'accessibilité.
    """Énumère les verdicts et les états d’exécution possibles d’un contrôle RGAA."""

    PASS = "pass"
    FAIL = "fail"
    NOT_APPLICABLE = "not_applicable"
    NOT_TESTED = "not_tested"
    NEEDS_REVIEW = "needs_review"
    ERROR = "error"


@dataclass
class Finding:
    """Un problème ou une observation concernant un élément."""

    # L'élément identifie la cible concernée par l'observation.
    element: str
    message: str
    recommendation: str | None = None
    # Les preuves facilitent l'explication et la vérification du résultat.
    evidence: dict[str, Any] = field(default_factory=dict)
    # Emplacement dans le fichier source : numéro de ligne et extrait HTML de l'élément.
    line: int | None = None
    snippet: str | None = None
    # Fichier concerné, tel que l'utilisateur l'a fourni (par exemple « pages/contact.html »).
    # Rempli par le runner avec la page auditée si le test ne l'a pas indiqué.
    file: str | None = None


@dataclass
class TestResult:
    """Résultat d'un test RGAA."""

    # Les identifiants permettent de relier le résultat au test et au critère.
    test_id: str
    criterion_id: str
    status: TestStatus
    summary: str
    findings: list[Finding] = field(default_factory=list)
    tested_elements: int = 0
    # Les métadonnées accueillent les détails propres à chaque implémentation.
    metadata: dict[str, Any] = field(default_factory=dict)
