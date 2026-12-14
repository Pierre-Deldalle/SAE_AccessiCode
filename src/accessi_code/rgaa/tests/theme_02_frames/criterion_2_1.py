"""RGAA 4.1.2 — critère 2.1 : chaque cadre a-t-il un titre de cadre ?"""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

from accessi_code.analysis.dom import get_element_identifier
from accessi_code.analysis.location import opening_tag
from accessi_code.models.audit_context import AuditContext
from accessi_code.models.capabilities import Capability
from accessi_code.models.result import TestResult, TestStatus
from accessi_code.rgaa.base import RGAATest
from accessi_code.rgaa.outcomes import build_result, make_outcome, not_applicable

RECOMMENDATION = "Ajouter un attribut title décrivant le contenu ou la fonction du cadre."
# Texte à remplacer dans l'exemple : le titre lui-même dépend du contenu du cadre.
TITLE_PLACEHOLDER = "[contenu ou fonction du cadre]"


def title_example(frame: Tag, title: str | None = None) -> str:
    """Correction « avant → après » de la balise du cadre, avec ses vrais attributs."""
    return f"Exemple : {opening_tag(frame)} → {opening_tag(frame, title=title or TITLE_PLACEHOLDER)}"


class Test211(RGAATest):
    """2.1.1 : chaque cadre (iframe ou frame) a-t-il un attribut title ?"""

    test_id = "2.1.1"
    criterion_id = "2.1"
    required_capabilities = frozenset({Capability.DOM})

    async def run(self, context: AuditContext, services: Any | None = None) -> TestResult:
        """Exécute le contrôle 2.1.1. Chaque cadre (iframe ou frame) a-t-il un attribut title ?.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Statut du contrôle, résumé et observations utiles pour le rapport.

        Raises:
            ValueError: Le test 2.1.1 nécessite un DOM.
        """
        if not isinstance(context.dom, BeautifulSoup):
            raise ValueError("Le test 2.1.1 nécessite un DOM.")

        frames = context.dom.find_all(["iframe", "frame"])
        if not frames:
            return not_applicable(self, "Aucun cadre <iframe> ou <frame> détecté.")

        # Un title vide est un titre présent : sa pertinence relève du test 2.2.1.
        outcomes = [
            make_outcome(TestStatus.PASS)
            if frame.has_attr("title")
            else make_outcome(
                TestStatus.FAIL,
                get_element_identifier(frame, index),
                "Le cadre ne possède pas d'attribut title.",
                f"{RECOMMENDATION} {title_example(frame)}",
                node=frame,
                src=str(frame.get("src") or ""),
            )
            for index, frame in enumerate(frames)
        ]
        return build_result(self, outcomes, empty_summary="Aucun cadre détecté.", noun="cadre(s)")
