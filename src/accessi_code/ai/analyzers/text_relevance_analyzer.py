"""
Analyse de la pertinence de textes : titres de cadres, titres de sections,
intitulés de liens, étiquettes, légendes, boutons, titres de tableaux…

Les éléments sont envoyés par lots pour limiter le nombre d'appels au modèle,
et chaque réponse est mise en cache.
"""

from __future__ import annotations

from typing import Any

from accessi_code.ai.analyzers._base import (
    DEFAULT_BATCH_SIZE,
    SUGGESTION_LIMIT,
    JsonAnalyzer,
    read_confidence,
    read_explanation,
    read_strings,
    read_tristate,
    truncate,
)
from accessi_code.ai.cache import AnalysisCache, make_key
from accessi_code.ai.prompts.relevance import RELEVANCE_BATCH_PROMPT, RELEVANCE_KINDS, suggestion_parts
from accessi_code.ai.schemas import RelevanceAnalysis, RelevanceItem
from accessi_code.ai.text_safety import read_suggestion

TEXT_LIMIT = 300
HTML_LIMIT = 400
CONTEXT_LIMIT = 600
DETAIL_LIMIT = 300


class OllamaTextRelevanceAnalyzer(JsonAnalyzer):
    """Juge la pertinence de textes d'un même type, par lots."""

    def __init__(self, llm: Any, *, batch_size: int = DEFAULT_BATCH_SIZE) -> None:
        """Initialise les données et dépendances de OllamaTextRelevanceAnalyzer.

        Args:
            llm: Client du modèle de langage.
            batch_size: Nombre maximal d’éléments traités dans un lot.
        """
        super().__init__(llm)
        self.batch_size = batch_size
        self.cache: AnalysisCache[RelevanceAnalysis] = AnalysisCache()

    async def analyze_relevance(
        self,
        kind: str,
        items: list[RelevanceItem],
        *,
        prompt_template: str | None = None,
    ) -> list[RelevanceAnalysis]:
        """
        Retourne un jugement par élément, dans l'ordre des éléments fournis.

        Raises:
            ValueError: type inconnu ou réponse globalement inexploitable.
            RuntimeError: connexion au modèle impossible.
        """
        spec = RELEVANCE_KINDS.get(kind)
        if spec is None:
            raise ValueError(f"Type de pertinence inconnu : {kind}")
        if not items:
            return []

        payloads = [_payload(item, spec.text_limit) for item in items]
        template = RELEVANCE_BATCH_PROMPT if prompt_template is None else prompt_template

        def build_prompt(items_json: str) -> str:
            """Insère les éléments sérialisés dans le gabarit de la requête.

            Args:
                items_json: Texte associé à « items JSON ».

            Returns:
                Texte prêt à être utilisé par l’appelant.
            """
            return template.format(
                subject=spec.subject,
                rule=spec.rule,
                relevant_when=spec.relevant_when,
                not_relevant_examples=spec.not_relevant_examples,
                items=items_json,
                **suggestion_parts(spec),
            )

        return await self._run_batched(
            keys=[make_key("relevance", kind, prompt_template, payload) for payload in payloads],
            payloads=payloads,
            build_prompt=build_prompt,
            parse_item=lambda entry: _parse_relevance(entry, asks=bool(spec.suggestion or spec.suggestion_rule)),
            missing_item=_unknown,
            cache=self.cache,
            batch_size=self.batch_size,
        )


def _payload(item: RelevanceItem, text_limit: int = TEXT_LIMIT) -> dict[str, Any]:
    """Prépare les données textuelles et contextuelles à transmettre au modèle.

    Args:
        item: Élément individuel à traiter.
        text_limit: Entier associé à « text limit ».

    Returns:
        Dictionnaire contenant les données préparées.
    """
    payload: dict[str, Any] = {"text": truncate(item.text, text_limit)}
    if item.element_html:
        payload["html"] = truncate(item.element_html, HTML_LIMIT)
    if item.context:
        payload["context"] = truncate(item.context, CONTEXT_LIMIT)
    for key, value in item.details.items():
        if value:
            payload[key] = truncate(str(value), DETAIL_LIMIT)
    return payload


def _parse_relevance(entry: dict[str, Any], *, asks: bool = False) -> RelevanceAnalysis:
    """La proposition n'est gardée que si le type la demande et que l'élément est jugé non pertinent."""
    relevant = read_tristate(entry, "relevant")
    explanation, corrupted = read_explanation(entry)
    confidence = "low" if corrupted else read_confidence(entry.get("confidence"))
    return RelevanceAnalysis(
        relevant=None if corrupted else relevant,
        explanation=explanation,
        problems=read_strings(entry.get("problems")),
        uncertainties=read_strings(entry.get("uncertainties")),
        confidence=confidence,
        suggestion=read_suggestion(entry.get("suggestion"), max_chars=SUGGESTION_LIMIT)
        if asks and not corrupted and relevant is False and confidence != "low"
        else None,
    )


def _unknown(reason: str) -> RelevanceAnalysis:
    """Produit un résultat de repli à faible confiance avec le motif indiqué.

    Args:
        reason: Motif utilisé pour expliquer une absence de verdict ou une action.

    Returns:
        Résultat produit pour les données fournies.
    """
    return RelevanceAnalysis(relevant=None, explanation=reason, confidence="low")
