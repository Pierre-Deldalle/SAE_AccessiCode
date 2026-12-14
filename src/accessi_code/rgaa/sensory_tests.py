"""
Socle des tests RGAA sur les caractéristiques sensorielles : couleur (3.1),
forme, taille et position (10.9 et 10.10).

Chaque test choisit ses candidats (``analysis/sensory.py``) ; l'IA
(``sensory_analyzer``) juge ensuite chaque candidat :

- la caractéristique ne transmet pas d'information → NOT_APPLICABLE ;
- 3.1 / 10.9 : l'information repose uniquement sur elle → FAIL, sinon PASS ;
- 10.10 : l'autre moyen qui transmet l'information est-il pertinent ?
- confiance faible, réponse null ou pas d'IA → NEEDS_REVIEW ; exception → ERROR.

Les médias (vidéo, son, objets embarqués) ne peuvent pas être analysés par
l'IA : ils sont signalés pour vérification manuelle.

Vérification visuelle (``SensoryScreenshotTest``) : le VLM observe la capture
d'écran de la page, partie par partie. Ce qu'il repère devient un point à
vérifier (NEEDS_REVIEW), jamais une non-conformité ni une conformité : la
capture complète l'analyse du code sans la remplacer.
"""

from __future__ import annotations

import asyncio
from abc import abstractmethod
from pathlib import Path
from typing import Any, ClassVar

from bs4 import BeautifulSoup, Tag

from accessi_code.ai.schemas import SensoryCandidate
from accessi_code.analysis.image_elements import ImageElement, has_image_file
from accessi_code.analysis.screenshots import page_sections
from accessi_code.analysis.sensory import Candidate, identifier, media_elements
from accessi_code.analysis.structure import is_hidden
from accessi_code.models.audit_context import AuditContext
from accessi_code.models.capabilities import Capability
from accessi_code.models.result import TestResult, TestStatus
from accessi_code.rgaa.ai_decision import Verdict, get_analyzer, judge_sensory, judge_sensory_images
from accessi_code.rgaa.base import RGAATest
from accessi_code.rgaa.outcomes import Outcome, build_result, make_outcome, not_applicable
from accessi_code.rgaa.tests.theme_01_images._common import image_elements


class SensoryTest(RGAATest):
    """Paramètres communs : type d'analyse, messages et périmètre."""

    kind: ClassVar[str]
    judge_alternative: ClassVar[bool] = False
    # Emplacement (ligne, extrait), proposition de l'IA et exemple de correction des observations :
    # activés thème par thème (3.1, 10.9 et 10.10), pour ne pas changer les résultats des autres thèmes.
    detailed_results: ClassVar[bool] = False

    noun: ClassVar[str] = "élément(s)"
    empty_summary: ClassVar[str]
    fail_message: ClassVar[str]
    uncertain_message: ClassVar[str]
    recommendation: ClassVar[str]

    required_capabilities = frozenset({Capability.DOM})

    def _dom(self, context: AuditContext) -> BeautifulSoup:
        """Récupère le document HTML du contexte utilisé par le contrôle.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.

        Returns:
            Document HTML mis à disposition du contrôle.
        """
        if not isinstance(context.dom, BeautifulSoup):
            raise ValueError(f"Le test {self.test_id} nécessite un DOM.")
        return context.dom

    def _node(self, tag: Tag) -> Tag | None:
        """Prépare la référence HTML utilisée pour localiser le constat.

        Args:
            tag: Balise HTML à examiner.

        Returns:
            Balise html, ou None si elle n’est pas disponible.
        """
        return tag if self.detailed_results else None

    def _outcome(
        self, element: str, verdict: Verdict, node: Tag | None = None, example: str = "", **evidence: Any
    ) -> Outcome:
        """Transforme le verdict sensoriel en observation et conserve les preuves exploitables.

        Args:
            element: Élément du document concerné par l’opération.
            verdict: Donnée « verdict » utilisée par ce traitement.
            node: Nœud de l’arbre HTML à traiter.
            example: Texte associé à « example ».
            **evidence: Éléments complémentaires permettant de justifier le résultat.

        Returns:
            Statut de l’élément et preuves associées.
        """
        recommendation = self.recommendation
        if self.detailed_results:
            recommendation = verdict.recommendation(recommendation)
            if verdict.status is TestStatus.FAIL:
                recommendation += example
        return make_outcome(
            verdict.status,
            element,
            verdict.message(self.fail_message, self.uncertain_message),
            recommendation,
            node=self._node(node) if node is not None else None,
            **evidence,
            **verdict.evidence,
        )

    def _result(self, outcomes: list[Outcome]) -> TestResult:
        """Regroupe les observations sensorielles dans le résultat du test.

        Args:
            outcomes: Résultats individuels des éléments examinés.

        Returns:
            Statut du contrôle, résumé et observations utiles pour le rapport.
        """
        return build_result(self, outcomes, empty_summary=self.empty_summary, noun=self.noun)


class SensoryTextTest(SensoryTest):
    """Passages de texte ou éléments repérés dans le DOM, jugés par lots."""

    @abstractmethod
    def candidates(self, context: AuditContext, soup: BeautifulSoup) -> list[Candidate]:
        """Sélectionne les éléments de page qui doivent être examinés par le contrôle.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            soup: Document HTML analysé avec Beautiful Soup.

        Returns:
            Liste des éléments qui correspondent aux données soumises.
        """
        raise NotImplementedError

    def example(self, candidate: Candidate) -> str:
        """« Exemple : avant → après » ajouté sur un FAIL quand la correction est mécanique ; vide sinon."""
        return ""

    async def run(self, context: AuditContext, services: Any | None = None) -> TestResult:
        """Exécute le contrôle sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Statut du contrôle, résumé et observations utiles pour le rapport.
        """
        soup = self._dom(context)
        candidates = self.candidates(context, soup)
        if not candidates:
            return not_applicable(self, self.empty_summary)

        items = [SensoryCandidate(item.text, item.html, item.context) for item in candidates]
        verdicts = await judge_sensory(services, self.kind, items, judge_alternative=self.judge_alternative)
        return self._result(
            [
                self._outcome(
                    item.identifier, verdict, item.tag, self.example(item), text=item.text[:300], **item.evidence
                )
                for item, verdict in zip(candidates, verdicts, strict=True)
            ]
        )


def informative_images(context: AuditContext) -> list[ImageElement]:
    """Images qui peuvent porter une information : celles déclarées décoratives sont exclues (RGAA 1.2)."""
    return [
        element
        for element in image_elements(context)
        if (element.functional or not element.marked_decorative) and not is_hidden(element.tag)
    ]


class SensoryImageTest(SensoryTest):
    """
    Images porteuses d'information : le VLM observe l'image lorsqu'un fichier
    est disponible ; sinon le LLM lit le code (SVG, canvas…) et les alternatives.
    """

    noun = "image(s)"
    optional_capabilities = frozenset({Capability.IMAGES})

    async def run(self, context: AuditContext, services: Any | None = None) -> TestResult:
        """Exécute le contrôle sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Statut du contrôle, résumé et observations utiles pour le rapport.
        """
        self._dom(context)
        images = informative_images(context)
        if not images:
            return not_applicable(self, self.empty_summary)

        with_file = [element for element in images if has_image_file(element)]
        without_file = [element for element in images if not has_image_file(element)]

        file_verdicts = await judge_sensory_images(
            services,
            self.kind,
            [element.image_info for element in with_file],
            judge_alternative=self.judge_alternative,
        )
        code_verdicts = await judge_sensory(
            services,
            self.kind,
            [
                SensoryCandidate(
                    element.alternatives_text() or "(aucune alternative textuelle)",
                    element.html[:400],
                    element.context_text,
                )
                for element in without_file
            ],
            judge_alternative=self.judge_alternative,
        )
        verdicts = {id(element): verdict for element, verdict in zip(with_file, file_verdicts, strict=True)}
        verdicts.update({id(element): verdict for element, verdict in zip(without_file, code_verdicts, strict=True)})

        return self._result(
            [
                self._outcome(
                    identifier(element.tag, index),
                    verdicts[id(element)],
                    element.tag,
                    source="image" if has_image_file(element) else "code",
                    alternatives=element.alternatives_text(),
                )
                for index, element in enumerate(images)
            ]
        )


class SensoryMediaTest(SensoryTest):
    """Médias dont le contenu ne peut pas être analysé : vérification manuelle, sans IA."""

    media: ClassVar[tuple[str, ...]]
    noun = "média(s)"

    async def run(self, context: AuditContext, services: Any | None = None) -> TestResult:
        """Exécute le contrôle sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Statut du contrôle, résumé et observations utiles pour le rapport.
        """
        soup = self._dom(context)
        elements = media_elements(soup, self.media)
        if not elements:
            return not_applicable(self, self.empty_summary)

        return self._result(
            [
                make_outcome(
                    TestStatus.NEEDS_REVIEW,
                    identifier(tag, index),
                    self.uncertain_message,
                    self.recommendation,
                    node=self._node(tag),
                    reason="media_not_analyzable",
                )
                for index, tag in enumerate(elements)
            ]
        )


# ----------------------------------------------------------------------
# Vérification visuelle de la capture d'écran
# ----------------------------------------------------------------------

# Éléments qui ne peuvent pas être l'élément affiché désigné par le VLM.
_NOT_DISPLAYED = {"html", "head", "body", "script", "style", "noscript", "template", "title", "meta", "link"}
MIN_MATCH_LENGTH = 3


def _normalized(text: str) -> str:
    """Uniformise le texte pour permettre la comparaison des valeurs.

    Args:
        text: Texte sur lequel porte la vérification.

    Returns:
        Texte prêt à être utilisé par l’appelant.
    """
    return " ".join(text.split()).casefold()


def element_showing(soup: BeautifulSoup, visible_text: str) -> Tag | None:
    """
    Élément le plus précis dont le texte contient ``visible_text`` (casse et
    espaces ignorés), pour situer une observation faite sur la capture.
    """
    wanted = _normalized(visible_text)
    if len(wanted) < MIN_MATCH_LENGTH:
        return None
    best: Tag | None = None
    best_length = 0
    for tag in soup.find_all(True):
        if tag.name in _NOT_DISPLAYED or is_hidden(tag):
            continue
        text = _normalized(tag.get_text(" "))
        if wanted in text and (best is None or len(text) < best_length):
            best, best_length = tag, len(text)
    return best


class SensoryScreenshotTest(SensoryTest):
    """
    Capture d'écran de la page observée par le VLM, partie par partie.

    - pas de capture (aucun lien saisi) → NOT_APPLICABLE, le critère n'est pas dégradé ;
    - rien de repéré → NOT_APPLICABLE ;
    - observation de confiance haute → NEEDS_REVIEW, située dans le code si le
      texte visible est retrouvé, sinon par sa partie de capture ;
    - observation de confiance faible ou moyenne : ignorée. Le VLM signale souvent
      des couleurs de charte graphique ; une seule fausse alerte ferait passer un
      critère conforme en « à vérifier ».
    - erreur du modèle sur une partie → ERROR pour cette partie.
    """

    noun = "observation(s) visuelle(s)"
    required_capabilities = frozenset()
    optional_capabilities = frozenset({Capability.SCREENSHOT, Capability.DOM})
    no_screenshot_summary: ClassVar[str] = (
        "Pas de capture d'écran de la page : vérification visuelle non réalisée "
        "(saisissez le lien de la page pour l'activer)."
    )
    visual_message: ClassVar[str] = "Repéré sur la capture d'écran de la page : {description}."
    empty_summary = "Rien n'a été repéré sur la capture d'écran."

    async def run(self, context: AuditContext, services: Any | None = None) -> TestResult:
        """Exécute le contrôle sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Statut du contrôle, résumé et observations utiles pour le rapport.
        """
        sections = await asyncio.to_thread(page_sections, context)
        if not sections:
            return not_applicable(self, self.no_screenshot_summary)

        analyzer = get_analyzer(services, "sensory_analyzer")
        if analyzer is None or getattr(analyzer, "vlm", None) is None:
            return self._result(
                [
                    make_outcome(
                        TestStatus.NEEDS_REVIEW,
                        "Capture d'écran de la page",
                        "Modèle de vision indisponible : la capture d'écran n'a pas été observée.",
                        self.recommendation,
                        file="Capture d'écran de la page",
                        reason="unavailable",
                    )
                ]
            )

        soup = context.dom if isinstance(context.dom, BeautifulSoup) else None
        total = len(sections)
        outcomes: list[Outcome] = []
        seen: set[str] = set()
        ignored = 0
        for part, section in enumerate(sections, start=1):
            place = f"Capture d'écran de la page, partie {part} sur {total}"
            try:
                observations = await analyzer.analyze_screenshot(self.kind, section, part, total)
            except Exception as error:
                outcomes.append(
                    make_outcome(
                        TestStatus.ERROR,
                        place,
                        f"La partie {part} de la capture n'a pas pu être observée : {error}",
                        file=place,
                        screenshot=str(section),
                    )
                )
                continue
            for observation in observations:
                if observation.confidence != "high":
                    ignored += 1
                    continue
                # Les parties se chevauchent : une même observation peut apparaître deux fois.
                key = _normalized(observation.visible_text) or _normalized(observation.description)
                if key in seen:
                    continue
                seen.add(key)
                outcomes.append(self._screenshot_outcome(observation, soup, place, section))

        return build_result(
            self,
            outcomes,
            empty_summary=(f"Rien n'a été repéré sur la capture d'écran ({total} partie(s) observée(s))."),
            noun=self.noun,
            metadata={"screenshot_parts": total, "ignored_not_confident": ignored},
        )

    def _screenshot_outcome(self, observation: Any, soup: BeautifulSoup | None, place: str, section: Path) -> Outcome:
        """Relie une observation de capture au document et prépare le résultat correspondant.

        Args:
            observation: Donnée « observation » utilisée par ce traitement.
            soup: Document HTML analysé avec Beautiful Soup.
            place: Texte associé à « place ».
            section: Chemin local associé à « section ».

        Returns:
            Statut de l’élément et preuves associées.
        """
        node = element_showing(soup, observation.visible_text) if soup is not None else None
        label = f"« {observation.visible_text} »" if observation.visible_text else place
        return make_outcome(
            TestStatus.NEEDS_REVIEW,
            identifier(node, 0) if node is not None else label,
            self.visual_message.format(description=observation.description.rstrip(".")),
            self.recommendation,
            node=node,
            file=None if node is not None else place,
            source="screenshot",
            screenshot=str(section),
            visible_text=observation.visible_text,
            confidence=observation.confidence,
        )
