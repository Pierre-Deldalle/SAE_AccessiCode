"""
Services IA simulés pour les tests unitaires RGAA (aucun appel Ollama).

``text_services`` fournit des analyseurs de pertinence et de structuration dont
chaque élément soumis reçoit la même réponse (ou une liste de réponses dans
l'ordre), ou qui lèvent l'exception fournie.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from accessi_code.ai.schemas import RelevanceAnalysis, SensoryAnalysis, StructureCandidateAnalysis
from accessi_code.service.audit_services import AuditServices


def relevance(
    relevant: bool | None = True,
    confidence: str = "high",
    problems: list[str] | None = None,
    *,
    suggestion: str | None = None,
):
    """Construit une réponse simulée de l’analyseur de pertinence.

    Args:
        relevant: Verdict simulé de pertinence.
        confidence: Niveau de confiance du modèle parmi low, medium et high.
        problems: Donnée « problems » utilisée par ce traitement.
        suggestion: Correction textuelle facultative.

    Returns:
        Résultat produit pour les données fournies.
    """
    return RelevanceAnalysis(
        relevant, "Analyse simulée.", problems=problems or [], confidence=confidence, suggestion=suggestion
    )


def structure(marked: bool | None = True, confidence: str = "high", *, suggestion: str | None = None):
    """Construit une réponse simulée du classificateur de structure.

    Args:
        marked: Verdict simulé sur la nécessité d’un balisage structurel.
        confidence: Niveau de confiance du modèle parmi low, medium et high.
        suggestion: Correction textuelle facultative.

    Returns:
        Résultat produit pour les données fournies.
    """
    return StructureCandidateAnalysis(marked, "Analyse simulée.", confidence=confidence, suggestion=suggestion)


def sensory(
    conveys: bool | None = True,
    relies_only: bool | None = False,
    alternative: bool | None = True,
    confidence: str = "high",
    *,
    suggestion: str | None = None,
):
    """Construit une réponse simulée de l’analyseur sensoriel.

    Args:
        conveys: Indique si la caractéristique sensorielle transmet une information.
        relies_only: Indique si l’information repose uniquement sur cette caractéristique.
        alternative: Alternative textuelle ou verdict simulé sur sa pertinence, selon la signature.
        confidence: Niveau de confiance du modèle parmi low, medium et high.
        suggestion: Correction textuelle facultative.

    Returns:
        Résultat produit pour les données fournies.
    """
    return SensoryAnalysis(
        conveys, relies_only, alternative, "Analyse simulée.", confidence=confidence, suggestion=suggestion
    )


def _responder(value: Any):
    """Crée le rappel qui distribue les réponses simulées aux éléments du lot.

    Args:
        value: Valeur à normaliser, valider ou convertir.

    Returns:
        Résultat produit pour les données fournies.
    """

    def respond(kind, items):
        """Renvoie les réponses simulées dans l’ordre des éléments demandés.

        Args:
            kind: Mode d’analyse qui détermine les règles à appliquer.
            items: Éléments d’entrée associés aux résultats dans le même ordre.

        Returns:
            Résultat produit pour les données fournies.
        """
        if isinstance(value, list):
            return list(value[: len(items)])
        return [value for _ in items]

    return respond


def text_services(
    *,
    relevance_answer: Any = None,
    structure_answer: Any = None,
    hierarchy_answer: Any = None,
    sensory_answer: Any = None,
    sensory_image_answer: Any = None,
) -> AuditServices:
    """Prépare les analyseurs simulés des tests à partir des réponses ou exceptions fournies.

    Args:
        relevance_answer: Réponse ou exception simulée pour l’analyse de pertinence.
        structure_answer: Réponse ou exception simulée pour la classification de structure.
        hierarchy_answer: Réponse ou exception simulée pour la hiérarchie des titres.
        sensory_answer: Réponse ou exception simulée pour l’analyse sensorielle du texte.
        sensory_image_answer: Réponse ou exception simulée pour l’analyse sensorielle de l’image.

    Returns:
        Services d’audit disponible pour la suite du traitement.
    """
    text = AsyncMock()
    answer = relevance_answer if relevance_answer is not None else relevance()
    if isinstance(answer, Exception):
        text.analyze_relevance.side_effect = answer
    else:
        text.analyze_relevance.side_effect = _responder(answer)

    struct = AsyncMock()
    answer = structure_answer if structure_answer is not None else structure()
    if isinstance(answer, Exception):
        struct.classify_candidates.side_effect = answer
    else:
        struct.classify_candidates.side_effect = _responder(answer)

    hierarchy = hierarchy_answer if hierarchy_answer is not None else relevance()
    if isinstance(hierarchy, Exception):
        struct.analyze_heading_hierarchy.side_effect = hierarchy
    else:
        struct.analyze_heading_hierarchy.return_value = hierarchy

    senses = AsyncMock()
    answer = sensory_answer if sensory_answer is not None else sensory()
    if isinstance(answer, Exception):
        senses.analyze_texts.side_effect = answer
    else:
        senses.analyze_texts.side_effect = _responder(answer)
    answer = sensory_image_answer if sensory_image_answer is not None else sensory()
    if isinstance(answer, Exception):
        senses.analyze_image.side_effect = answer
    else:
        senses.analyze_image.return_value = answer

    return AuditServices(text_relevance_analyzer=text, structure_analyzer=struct, sensory_analyzer=senses)
