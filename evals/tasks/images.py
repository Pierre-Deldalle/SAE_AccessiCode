import re
import unicodedata
from dataclasses import asdict
from pathlib import Path
from typing import Any

from accessi_code.ai.analyzers.image_analyzer import OllamaImageAnalyzer
from accessi_code.ai.analyzers.sensory_analyzer import OllamaSensoryAnalyzer
from accessi_code.ai.prompts.images import (
    ALTERNATIVE_RELEVANCE_PROMPT,
    DETAILED_DESCRIPTION_PROMPT,
    IMAGE_ELEMENT_ROLE_PROMPT,
    IMAGE_INFORMATION_PROMPT,
    IMAGE_INFORMATION_ROLE_PROMPT,
    IMAGE_MAP_AREA_ROLE_PROMPT,
    IMAGE_PROFILE_PROMPT,
)
from accessi_code.ai.prompts.sensory import SENSORY_IMAGE_PROMPT
from accessi_code.ai.schemas import VisualObservation
from accessi_code.analysis.images import DetailedDescription, ImageInfo, ImageMapAreaInfo
from accessi_code.service.audit_services import AuditServices
from evals.models.case import EvalCase
from evals.models.result import EvalGrade
from evals.tasks.analyzer import AnalyzerTask, DecisionFieldsTask, SingleDecisionTask
from evals.tasks.base import EvalTask
from evals.tasks.text import SENSORY_CONTRACT, SENSORY_FIELDS

VISUAL_ASSETS = Path(__file__).resolve().parents[1] / "datasets" / "image_observation" / "assets"
ROLE_CONTRACT = (
    "Un objet JSON avec information_bearing (true, false ou null), explanation, uncertainties et confidence."
)
ROLE_RULES = (
    "Détermine si l'élément contribue à l'information ou à une fonction dans ce contexte. "
    "Ne déduis pas son rôle de la seule présence d'une alternative. "
    "Réserve null aux cas où les preuves ne permettent pas de conclure."
)
IMAGE_PROFILE_FIELDS = (
    "information_bearing",
    "is_captcha",
    "contains_text",
    "needs_detailed_description",
    "text_replaceable",
)


class ReferenceImageAnalyzer(OllamaImageAnalyzer):
    """Fournit une observation annotée pour isoler le prompt textuel du VLM."""

    def __init__(self, analyzer: OllamaImageAnalyzer, reference: dict[str, Any]):
        """Initialise les données et dépendances de ReferenceImageAnalyzer.

        Args:
            analyzer: Donnée « analyzer » utilisée par ce traitement.
            reference: Référence à partir de laquelle la ressource ou la valeur est retrouvée.
        """
        super().__init__(vlm=analyzer.vlm, llm=analyzer.llm)
        self.reference = VisualObservation(**reference)

    async def observe(self, image: ImageInfo, *, prompt_template: str | None = None) -> VisualObservation:
        """Fournit l’observation visuelle de référence utilisée pour ce cas.

        Args:
            image: Informations de l’image, avec sa source et son contexte.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Résultat produit pour les données fournies.
        """
        return self.reference


def _image(case: EvalCase) -> ImageInfo:
    """Construit les données d’image à partir des champs du cas d’évaluation.

    Args:
        case: Cas contenant les entrées et le résultat attendu.

    Returns:
        Informations d’image disponible pour la suite du traitement.
    """
    data = case.input_data
    return ImageInfo(
        src=case.id,
        alt=data.get("alt"),
        element_html=data.get("element_html", ""),
        context_text=data.get("context", ""),
    )


def _normalized(text: str) -> str:
    """Uniformise le texte pour permettre la comparaison des valeurs.

    Args:
        text: Texte sur lequel porte la vérification.

    Returns:
        Texte prêt à être utilisé par l’appelant.
    """
    folded = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"\w+", "".join(ch for ch in folded if not unicodedata.combining(ch))))


class VisualObservationTask(AnalyzerTask):
    """Note des faits visibles annotés, avec plusieurs formulations acceptées."""

    def grade_response(self, expected: dict, actual: dict) -> EvalGrade:
        # Les incertitudes n'établissent pas qu'un fait a été observé.
        """Compare les faits visuels annotés aux observations et relève les contradictions.

        Args:
            expected: Référence annotée ou résultat que le scénario doit obtenir.
            actual: Réponse effectivement obtenue après l’appel à l’analyseur.

        Returns:
            Note et diagnostics établis à partir du résultat du modèle.
        """
        statement = f" {_normalized(' '.join([actual['summary'], *actual['important_information']]))} "
        missing = [
            alternatives[0]
            for alternatives in expected["facts"]
            if not any(f" {_normalized(term)} " in statement for term in alternatives)
        ]
        contradicted = [term for term in expected.get("contradictions", []) if f" {_normalized(term)} " in statement]
        issues = []
        if missing:
            issues.append("missing_visual_facts")
        if contradicted:
            issues.append("contradicted_visual_facts")
        if not actual["summary"].strip():
            issues.append("missing_summary")
        coverage = 1 - len(missing) / len(expected["facts"])
        return EvalGrade(
            correct=not issues,
            score=100 * coverage if not contradicted and actual["summary"].strip() else 0.0,
            actual_decision={"observations": actual, "missing_facts": missing, "contradictions": contradicted},
            decision_issues=tuple(issues),
            critical_error=bool(contradicted),
        )


def build_image_tasks(services: AuditServices) -> list[EvalTask]:
    """Associe les gabarits d’image aux analyseurs disponibles dans les services d’audit.

    Args:
        services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

    Returns:
        Liste des éléments qui correspondent aux données soumises.
    """
    analyzer = services.image_analyzer
    if analyzer is None:
        return []

    async def observation(case: EvalCase, prompt: str | None) -> dict:
        """Fait décrire le fichier image annoté par le modèle de vision.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        asset = (VISUAL_ASSETS / case.input_data["image"]).resolve()
        if not asset.is_relative_to(VISUAL_ASSETS.resolve()) or not asset.is_file():
            raise ValueError(f"{case.id} : image d'évaluation introuvable.")
        image = _image(case)
        image.image_path = str(asset)
        return asdict(await analyzer.observe(image, prompt_template=prompt))

    async def image_role(case: EvalCase, prompt: str | None) -> dict:
        """Évalue le rôle informatif de l’image à partir de l’observation visuelle de référence.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        image_analyzer = ReferenceImageAnalyzer(analyzer, case.input_data["visual"])
        return asdict(await image_analyzer.analyze_information_role(_image(case), prompt_template=prompt))

    async def element_role(case: EvalCase, prompt: str | None) -> dict:
        """Évalue le rôle informatif de l’élément HTML sans fournir une image rendue.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        image = _image(case)
        return asdict(
            await analyzer.analyze_element_information_role(
                image.element_html, image.context_text, prompt_template=prompt
            )
        )

    async def area_role(case: EvalCase, prompt: str | None) -> dict:
        """Évalue le rôle de la zone interactive et fournit une observation de référence si disponible.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        data = case.input_data
        image_analyzer = ReferenceImageAnalyzer(analyzer, data["visual"]) if "visual" in data else analyzer
        area = ImageMapAreaInfo(
            element_html=data["area_html"],
            index=0,
            alt=None,
            aria_label=None,
            href=data.get("href"),
            shape=data.get("shape"),
            coords=data.get("coords"),
            map_name=None,
            context_text=data["context"],
            image=_image(case) if "visual" in data else None,
        )
        return asdict(await image_analyzer.analyze_area_information_role(area, prompt_template=prompt))

    async def description(case: EvalCase, prompt: str | None) -> dict:
        """Évalue la fidélité de la description détaillée aux informations visuelles annotées.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        image_analyzer = ReferenceImageAnalyzer(analyzer, case.input_data["visual"])
        text = DetailedDescription(source="longdesc", content=case.input_data["description"])
        return asdict(await image_analyzer.analyze(_image(case), text, prompt_template=prompt))

    async def profile(case: EvalCase, prompt: str | None) -> dict:
        """Évalue le profil RGAA de l’image ou de l’élément HTML selon les données disponibles.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        image = _image(case)
        if "visual" in case.input_data:
            image_analyzer = ReferenceImageAnalyzer(analyzer, case.input_data["visual"])
            return asdict(await image_analyzer.profile(image, prompt_template=prompt))
        return asdict(await analyzer.profile_element(image.element_html, image.context_text, prompt_template=prompt))

    async def alternative(case: EvalCase, prompt: str | None) -> dict:
        """Évalue la pertinence et la concision de l’alternative dans le mode indiqué.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        data = case.input_data
        image = _image(case)
        image_analyzer = ReferenceImageAnalyzer(analyzer, data["visual"]) if "visual" in data else analyzer
        return asdict(
            await image_analyzer.analyze_alternative(
                element_html=image.element_html,
                alternative=data["alternative"],
                context=image.context_text,
                image=image if "visual" in data else None,
                mode=data["mode"],
                prompt_template=prompt,
            )
        )

    async def sensory(case: EvalCase, prompt: str | None) -> dict:
        """Évalue l’information sensorielle en réutilisant l’observation visuelle annotée.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        image_analyzer = ReferenceImageAnalyzer(analyzer, case.input_data["visual"])
        sensory_analyzer = OllamaSensoryAnalyzer(services.sensory_analyzer.llm, image_analyzer)
        return asdict(
            await sensory_analyzer.analyze_image(case.input_data["kind"], _image(case), prompt_template=prompt)
        )

    tasks: list[EvalTask] = [
        VisualObservationTask(
            "image_observation",
            IMAGE_INFORMATION_PROMPT,
            "Décrire directement les faits visibles d’une image.",
            "Un objet JSON avec summary (texte), important_information et uncertainties (listes de textes).",
            "Rapporte les objets, relations, textes et valeurs lisibles. Distingue les faits visibles des hypothèses.",
            observation,
        ),
        SingleDecisionTask(
            "image_information_role",
            IMAGE_INFORMATION_ROLE_PROMPT,
            "Juger le rôle informationnel d’une image avec son observation visuelle.",
            ROLE_CONTRACT,
            ROLE_RULES,
            image_role,
            decision_key="information_bearing",
        ),
        SingleDecisionTask(
            "image_element_role",
            IMAGE_ELEMENT_ROLE_PROMPT,
            "Juger le rôle informationnel d’un élément HTML sans image rendue.",
            ROLE_CONTRACT,
            ROLE_RULES + " Ne suppose pas de contenu visuel absent du dossier.",
            element_role,
            decision_key="information_bearing",
        ),
        SingleDecisionTask(
            "image_map_area_role",
            IMAGE_MAP_AREA_ROLE_PROMPT,
            "Juger la fonction d’une zone d’image réactive.",
            ROLE_CONTRACT,
            ROLE_RULES + " Examine notamment la destination et la fonction de la zone.",
            area_role,
            decision_key="information_bearing",
        ),
        DecisionFieldsTask(
            "image_detailed_description",
            DETAILED_DESCRIPTION_PROMPT,
            "Distinguer une description détaillée d’un intitulé court et juger sa fidélité.",
            "Un objet JSON avec is_detailed_description et relevant (true, false ou null), explanation, "
            "missing_information, contradictions, uncertainties, confidence et suggestion. "
            "Si relevant vaut false et la confiance est medium ou high, propose une description fidèle "
            "aux faits observés quand ils suffisent. Sinon, retourne null dans suggestion.",
            "Identifie d’abord si le texte décrit réellement l’image. Pour une description détaillée, "
            "vérifie les informations essentielles et les contradictions avec les faits observés.",
            description,
            fields=("is_detailed_description", "relevant"),
        ),
        DecisionFieldsTask(
            "image_profile",
            IMAGE_PROFILE_PROMPT,
            "Établir le profil RGAA d’une image à partir du HTML, du contexte et des faits visuels.",
            "Un objet JSON avec "
            + ", ".join(IMAGE_PROFILE_FIELDS)
            + " (true, false ou null), text_content, explanation, uncertainties et confidence.",
            "Traite chaque propriété séparément. Ne confonds pas texte réel, légende et alternative HTML. "
            "Une observation absente ne justifie pas une conclusion négative.",
            profile,
            fields=IMAGE_PROFILE_FIELDS,
            text_fields=("text_content",),
        ),
        DecisionFieldsTask(
            "image_alternative",
            ALTERNATIVE_RELEVANCE_PROMPT,
            "Juger la pertinence et la concision d’une alternative d’image ou de CAPTCHA.",
            "Un objet JSON avec relevant et concise (true, false ou null), explanation, "
            "missing_information, uncertainties, confidence et suggestion. Si relevant ou concise vaut false "
            "et la confiance est medium ou high, propose une alternative étayée ou retourne null si les "
            "informations ne suffisent pas. Pour un CAPTCHA, ne révèle ni la réponse ni le code.",
            "Suit le mode injecté. Pour un CAPTCHA, évalue sa nature et sa fonction sans dévoiler la réponse. "
            "Évalue la concision indépendamment de la fidélité au contenu.",
            alternative,
            fields=("relevant", "concise"),
        ),
    ]
    if services.sensory_analyzer is not None:
        tasks.append(
            DecisionFieldsTask(
                "sensory_image",
                SENSORY_IMAGE_PROMPT,
                "Évaluer une information sensorielle dans une image à partir des faits observés.",
                "Un objet JSON avec " + SENSORY_CONTRACT,
                "Applique la règle injectée. Vérifie si le même message existe en texte, symbole ou motif, "
                "et si cet équivalent est précis.",
                sensory,
                fields=SENSORY_FIELDS,
            )
        )
    return tasks
