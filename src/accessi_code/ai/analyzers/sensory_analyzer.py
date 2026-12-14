"""
Analyse des informations transmises par une caractéristique sensorielle :
couleur (RGAA 3.1), forme, taille ou position (RGAA 10.9 et 10.10).

Les textes sont envoyés par lots au LLM. Les images réutilisent
l'observation visuelle de l'analyseur d'images (un seul appel VLM par image).
Les parties de la capture d'écran de la page sont observées directement par le
VLM, qui liste les informations données uniquement par la caractéristique.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from accessi_code.ai.analyzers._base import (
    DEFAULT_BATCH_SIZE,
    STRICT_JSON_SUFFIX,
    SUGGESTION_LIMIT,
    JsonAnalyzer,
    read_confidence,
    read_explanation,
    read_strings,
    read_tristate,
    truncate,
)
from accessi_code.ai.cache import AnalysisCache, make_key
from accessi_code.ai.json_utils import parse_ai_json
from accessi_code.ai.prompts.sensory import (
    SCREENSHOT_RULES,
    SENSORY_BATCH_PROMPT,
    SENSORY_IMAGE_PROMPT,
    SENSORY_RULES,
    SENSORY_SCREENSHOT_PROMPT,
    SENSORY_SUGGESTION_KINDS,
    sensory_suggestion_parts,
)
from accessi_code.ai.schemas import ScreenshotObservation, SensoryAnalysis, SensoryCandidate
from accessi_code.ai.text_safety import clean_explanation, read_suggestion
from accessi_code.analysis.images import ImageInfo

TEXT_LIMIT = 500
HTML_LIMIT = 400
CONTEXT_LIMIT = 600
VISIBLE_TEXT_LIMIT = 120
# Observations retenues au plus par partie de capture : au-delà, la réponse est sans doute incohérente.
MAX_SCREENSHOT_ISSUES = 10


class OllamaSensoryAnalyzer(JsonAnalyzer):
    """Juge si une information repose uniquement sur une caractéristique sensorielle."""

    def __init__(
        self,
        llm: Any,
        image_analyzer: Any | None = None,
        *,
        vlm: Any | None = None,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        """Initialise les données et dépendances de OllamaSensoryAnalyzer.

        Args:
            llm: Client du modèle de langage.
            image_analyzer: Analyseur d’images utilisé pour obtenir les faits visuels.
            vlm: Client du modèle capable d’observer des images.
            batch_size: Nombre maximal d’éléments traités dans un lot.
        """
        super().__init__(llm)
        self.image_analyzer = image_analyzer
        # Modèle de vision, pour observer la capture d'écran de la page.
        self.vlm = vlm
        self.batch_size = batch_size
        self.cache: AnalysisCache[SensoryAnalysis] = AnalysisCache()
        self.screenshot_cache: AnalysisCache[list[ScreenshotObservation]] = AnalysisCache()

    async def analyze_texts(
        self,
        kind: str,
        candidates: list[SensoryCandidate],
        *,
        prompt_template: str | None = None,
    ) -> list[SensoryAnalysis]:
        """Un résultat par candidat, dans l'ordre fourni."""
        rule = _rule(kind)
        if not candidates:
            return []

        payloads = [
            {
                "text": truncate(candidate.text, TEXT_LIMIT),
                "html": truncate(candidate.element_html, HTML_LIMIT),
                "context": truncate(candidate.context, CONTEXT_LIMIT),
            }
            for candidate in candidates
        ]

        template = SENSORY_BATCH_PROMPT if prompt_template is None else prompt_template
        return await self._run_batched(
            keys=[make_key("sensory", kind, prompt_template, payload) for payload in payloads],
            payloads=payloads,
            build_prompt=lambda items_json: template.format(
                rule=rule, items=items_json, **sensory_suggestion_parts(kind)
            ),
            parse_item=lambda entry: _parse_sensory(entry, asks=kind in SENSORY_SUGGESTION_KINDS),
            missing_item=_unknown,
            cache=self.cache,
            batch_size=self.batch_size,
            tokens_per_item=200,
        )

    async def analyze_image(
        self,
        kind: str,
        image: ImageInfo,
        *,
        prompt_template: str | None = None,
    ) -> SensoryAnalysis:
        """
        Analyse une image à partir de son observation visuelle.

        Raises:
            RuntimeError: si aucun analyseur d'images n'est disponible.
        """
        rule = _rule(kind)
        if self.image_analyzer is None:
            raise RuntimeError("L'analyse sensorielle d'une image nécessite l'analyseur d'images.")

        key = make_key(
            "sensory_image",
            kind,
            prompt_template,
            image.image_path or image.src,
            image.element_html,
            image.context_text,
        )
        cached = self.cache.get(key)
        if cached is not None:
            return cached

        visual = await self.image_analyzer.observe(image)

        template = SENSORY_IMAGE_PROMPT if prompt_template is None else prompt_template
        data = await self._generate_json(
            template.format(
                rule=rule,
                element_html=truncate(image.element_html, HTML_LIMIT),
                context=truncate(image.context_text, CONTEXT_LIMIT),
                visual_observations=json.dumps(asdict(visual), ensure_ascii=False),
                **sensory_suggestion_parts(kind),
            )
        )

        analysis = _parse_sensory(data, asks=kind in SENSORY_SUGGESTION_KINDS)
        self.cache.set(key, analysis)
        return analysis

    async def analyze_screenshot(
        self,
        kind: str,
        image: Path,
        part: int = 1,
        total: int = 1,
    ) -> list[ScreenshotObservation]:
        """
        Informations données uniquement par la caractéristique, repérées sur une
        partie de la capture d'écran de la page.

        Raises:
            RuntimeError: si aucun modèle de vision n'est disponible.
            ValueError: si le modèle ne produit pas de JSON exploitable.
        """
        rule = SCREENSHOT_RULES.get(kind)
        if rule is None:
            raise ValueError(f"Type d'analyse sensorielle inconnu : {kind}")
        if self.vlm is None:
            raise RuntimeError("L'observation de la capture d'écran nécessite un modèle de vision.")

        path = Path(image)
        stat = path.stat()
        key = make_key("sensory_screenshot", kind, str(path), stat.st_size, stat.st_mtime_ns, part, total)
        cached = self.screenshot_cache.get(key)
        if cached is not None:
            return cached

        prompt = SENSORY_SCREENSHOT_PROMPT.format(part=part, total=total, rule=rule)
        last_error: Exception | None = None
        for candidate in (prompt, f"{prompt}\n\n{STRICT_JSON_SUFFIX}"):
            response = await self.vlm.generate(
                candidate, image=path, format="json", max_tokens=self.max_tokens, temperature=0
            )
            try:
                observations = _parse_screenshot(parse_ai_json(response))
                break
            except ValueError as error:
                last_error = error
        else:
            raise ValueError(f"Réponse JSON inexploitable : {last_error}")

        self.screenshot_cache.set(key, observations)
        return observations


def _parse_screenshot(data: dict[str, Any]) -> list[ScreenshotObservation]:
    """
    Observations lues dans la réponse du VLM.

    Raises:
        ValueError: si le champ « issues » manque ou n'est pas une liste.
    """
    issues = data.get("issues")
    if not isinstance(issues, list):
        raise ValueError("Le champ issues doit être une liste.")
    observations = []
    for issue in issues[:MAX_SCREENSHOT_ISSUES]:
        if not isinstance(issue, dict):
            continue
        description, corrupted = clean_explanation(issue.get("description"))
        if corrupted:
            continue
        observations.append(
            ScreenshotObservation(
                description=description,
                visible_text=truncate(str(issue.get("visible_text") or ""), VISIBLE_TEXT_LIMIT),
                confidence=read_confidence(issue.get("confidence")),
            )
        )
    return observations


def _rule(kind: str) -> str:
    """Retrouve la consigne correspondant au type d’information sensorielle.

    Args:
        kind: Mode d’analyse qui détermine les règles à appliquer.

    Returns:
        Texte prêt à être utilisé par l’appelant.
    """
    rule = SENSORY_RULES.get(kind)
    if rule is None:
        raise ValueError(f"Type d'analyse sensorielle inconnu : {kind}")
    return rule


def _parse_sensory(entry: dict[str, Any], *, asks: bool = False) -> SensoryAnalysis:
    """
    La proposition n'est gardée que si le type la demande, que la caractéristique porte une
    information et qu'il manque un autre moyen (ou que celui-ci n'est pas pertinent).
    """
    flags = {
        name: read_tristate(entry, name)
        for name in ("conveys_information", "relies_only_on_sensory", "alternative_relevant")
    }
    explanation, corrupted = read_explanation(entry)
    confidence = "low" if corrupted else read_confidence(entry.get("confidence"))
    if corrupted:
        flags = dict.fromkeys(flags)
    relies_only = flags["relies_only_on_sensory"]
    lacks_alternative = relies_only is True or (relies_only is False and flags["alternative_relevant"] is False)
    return SensoryAnalysis(
        **flags,
        explanation=explanation,
        characteristics=read_strings(entry.get("characteristics")),
        uncertainties=read_strings(entry.get("uncertainties")),
        confidence=confidence,
        suggestion=read_suggestion(entry.get("suggestion"), max_chars=SUGGESTION_LIMIT)
        if asks and confidence != "low" and flags["conveys_information"] is True and lacks_alternative
        else None,
    )


def _unknown(reason: str) -> SensoryAnalysis:
    """Produit un résultat de repli à faible confiance avec le motif indiqué.

    Args:
        reason: Motif utilisé pour expliquer une absence de verdict ou une action.

    Returns:
        Résultat produit pour les données fournies.
    """
    return SensoryAnalysis(
        conveys_information=None,
        relies_only_on_sensory=None,
        alternative_relevant=None,
        explanation=reason,
        confidence="low",
    )
