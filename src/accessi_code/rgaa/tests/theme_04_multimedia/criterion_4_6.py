from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

from accessi_code.analysis.location import location_fields
from accessi_code.analysis.media import (
    find_adjacent_media_alternatives,
    find_temporal_media,
    is_media_exempt,
    media_identifier,
)
from accessi_code.models.audit_context import AuditContext
from accessi_code.models.capabilities import Capability
from accessi_code.models.result import Finding, TestResult, TestStatus
from accessi_code.rgaa.base import RGAATest


class _Criterion46Test(RGAATest):
    """Mutualise les vérifications de pertinence de l’audiodescription."""

    required_capabilities = frozenset({Capability.DOM})
    media_description: str

    async def run(
        self,
        context: AuditContext,
        services: Any | None = None,
    ) -> TestResult:
        """Exécute le contrôle sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Statut du contrôle, résumé et observations utiles pour le rapport.
        """
        if not isinstance(context.dom, BeautifulSoup):
            raise ValueError(f"Le test {self.test_id} nécessite un DOM.")

        videos = [
            item for item in find_temporal_media(context.dom) if item.kind == "video" and not is_media_exempt(item.tag)
        ]

        if not videos:
            return TestResult(
                self.test_id,
                self.criterion_id,
                TestStatus.NOT_APPLICABLE,
                f"Aucun média vidéo {self.media_description} détecté.",
            )

        findings: list[Finding] = []

        for item in videos:
            tracks = _description_tracks(item.tag)

            alternatives = find_adjacent_media_alternatives(item.tag)

            description_links = [
                element for element in alternatives.links_or_buttons if _is_audio_description_alternative(element)
            ]

            element_id = media_identifier(item.tag, item.index)

            has_audio_description = bool(tracks or description_links)

            if has_audio_description:
                message = (
                    "Une audiodescription candidate a été détectée. "
                    "La pertinence de son contenu doit être vérifiée "
                    "manuellement."
                )

                recommendation = (
                    "Vérifier que l'audiodescription restitue toutes "
                    "les informations visuelles pertinentes qui peuvent "
                    "être vocalisées dans les blancs de la bande sonore "
                    "principale, notamment les textes incrustés, et "
                    "qu'elle est synchronisée avec le média."
                )

            else:
                message = (
                    "Aucune audiodescription clairement identifiable "
                    "n'a été détectée pour ce média. La présence d'une "
                    "audiodescription doit être vérifiée conformément "
                    "au test 4.6."
                )

                recommendation = (
                    "Vérifier manuellement si le média possède une "
                    "audiodescription synchronisée. Si une "
                    "audiodescription est présente, vérifier sa "
                    "pertinence, notamment les informations visuelles "
                    "et les textes incrustés."
                )

            findings.append(
                Finding(
                    element=element_id,
                    message=message,
                    recommendation=recommendation,
                    evidence={
                        "test_scope": self.media_description,
                        "audio_description_requires_review": True,
                        "description_tracks_count": len(tracks),
                        "track_sources": [str(track.get("src", "")) for track in tracks],
                        "adjacent_audio_description_alternatives": len(description_links),
                        "has_audio_description_candidate": (has_audio_description),
                    },
                    **location_fields(item.tag),
                )
            )

        return TestResult(
            self.test_id,
            self.criterion_id,
            TestStatus.NEEDS_REVIEW,
            (
                f"{len(videos)} média(s) vidéo {self.media_description} "
                "à vérifier pour la pertinence de l'audiodescription "
                "synchronisée."
            ),
            findings=findings,
            tested_elements=len(videos),
            metadata={
                "candidate_media": len(videos),
                "audio_description_requires_review": True,
            },
        )


class Test461(_Criterion46Test):
    """Contrôle 4.6.1, rattaché à ce critère du RGAA. Pour chaque média temporel pré-enregistré ayant une
    audiodescription synchronisée, celle-ci est-elle pertinente ?
    """

    test_id = "4.6.1"
    criterion_id = "4.6"
    media_description = "seulement vidéo"


class Test462(_Criterion46Test):
    """Contrôle 4.6.2, rattaché à ce critère du RGAA. Pour chaque média temporel pré-enregistré ayant une
    audiodescription synchronisée, celle-ci est-elle pertinente ?
    """

    test_id = "4.6.2"
    criterion_id = "4.6"
    media_description = "synchronisé"


def _description_tracks(tag: Tag) -> list[Tag]:
    """
    Recherche les pistes d'audiodescription directement associées
    à la vidéo.

    Une piste est considérée comme candidate si :
    - elle est une balise <track> ;
    - son attribut kind vaut "descriptions" ;
    - son attribut src est renseigné.
    """
    return [
        track
        for track in tag.find_all("track", recursive=False)
        if str(track.get("kind", "")).strip().lower() == "descriptions" and str(track.get("src", "")).strip()
    ]


def _is_audio_description_alternative(element: Tag) -> bool:
    """
    Détermine si un lien ou bouton adjacent semble proposer
    une version avec audiodescription.
    """

    values = [
        element.get_text(" ", strip=True),
        str(element.get("href", "")),
        str(element.get("aria-label", "")),
        str(element.get("title", "")),
    ]

    text = " ".join(values).casefold()

    text = text.replace("-", " ").replace("_", " ")

    return any(
        phrase in text
        for phrase in (
            "audiodescription",
            "audio description",
            "description audio",
            "version audio",
        )
    )
