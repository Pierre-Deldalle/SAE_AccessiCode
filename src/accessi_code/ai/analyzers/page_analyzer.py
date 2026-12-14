from __future__ import annotations

import asyncio
import re
from typing import Any

import aiohttp

from accessi_code.ai.clients.llm import OllamaLLM
from accessi_code.ai.json_utils import parse_ai_json
from accessi_code.ai.prompts.page import (
    LANGUAGE_PROMPT,
    TITLE_PROMPT,
)
from accessi_code.ai.schemas import (
    AIConfidence,
    LanguageAnalysis,
    TitleAnalysis,
)
from accessi_code.ai.text_safety import read_suggestion


class OllamaPageAnalyzer:
    """
    Analyseur sémantique des informations générales d'une page.
    """

    def __init__(
        self,
        llm: OllamaLLM,
    ):
        """Initialise les données et dépendances de OllamaPageAnalyzer.

        Args:
            llm: Client du modèle de langage.
        """
        self.llm = llm

    async def analyze_language(
        self,
        lang: str,
        content: str,
        *,
        prompt_template: str | None = None,
    ) -> LanguageAnalysis:
        """
        Compare une langue déclarée au contenu principal.
        """
        template = LANGUAGE_PROMPT if prompt_template is None else prompt_template
        prompt = template.format(
            lang=lang,
            content=content,
        )

        data = await self._generate_json(prompt)

        relevant = self._get_relevant(data)
        confidence = self._get_confidence(data.get("confidence"))

        return LanguageAnalysis(
            relevant=relevant,
            detected_language=str(
                data.get(
                    "detected_language",
                    "",
                )
            ),
            explanation=self._get_explanation(
                data.get("explanation"),
                fallback=("La correspondance entre la langue déclarée et le contenu n'a pas pu être déterminée."),
            ),
            uncertainties=self._get_strings(data.get("uncertainties")),
            confidence=confidence,
            suggestion=read_suggestion(data.get("suggestion")) if relevant is False and confidence != "low" else None,
        )

    async def analyze_title(
        self,
        title: str,
        heading: str,
        content: str,
        *,
        prompt_template: str | None = None,
    ) -> TitleAnalysis:
        """
        Analyse la pertinence d'un titre par rapport à la page.
        """
        template = TITLE_PROMPT if prompt_template is None else prompt_template

        prompt = template.format(
            title=title,
            heading=heading,
            content=content,
        )

        data = await self._generate_json(
            prompt,
            max_tokens=250,
        )

        relevant = self._get_relevant(data)
        confidence = self._get_confidence(data.get("confidence"))

        return TitleAnalysis(
            relevant=relevant,
            explanation=self._get_explanation(
                data.get("explanation"),
                fallback="La pertinence du titre n'a pas pu être déterminée.",
            ),
            contradictions=self._get_strings(data.get("contradictions")),
            uncertainties=self._get_strings(data.get("uncertainties")),
            confidence=confidence,
            suggestion=read_suggestion(data.get("suggestion")) if relevant is False and confidence != "low" else None,
        )

    async def _generate_json(
        self,
        prompt: str,
        *,
        max_tokens: int = 600,
    ) -> dict[str, Any]:
        """
        Demande une réponse JSON au LLM.

        Une deuxième tentative ajoute une consigne de format plus stricte.
        """
        strict_prompt = (
            f"{prompt}\n\nIMPORTANT : retourne un unique objet JSON valide sans Markdown ni texte supplémentaire."
        )

        last_error: Exception | None = None

        for candidate in (
            prompt,
            strict_prompt,
        ):
            try:
                response = await self._generate_with_retry(candidate, max_tokens=max_tokens)

                return parse_ai_json(response)

            except ValueError as error:
                last_error = error

        raise ValueError(f"Réponse JSON LLM inexploitable : {last_error}")

    async def _generate_with_retry(
        self,
        prompt: str,
        *,
        max_tokens: int,
    ) -> str:
        """
        Effectue une seconde tentative en cas d'erreur réseau transitoire.
        """
        last_error: Exception | None = None

        for attempt in range(2):
            try:
                return await self.llm.generate(
                    prompt,
                    format="json",
                    max_tokens=max_tokens,
                    temperature=0,
                )

            except (
                aiohttp.ClientError,
                OSError,
                asyncio.TimeoutError,
            ) as error:
                last_error = error

                if attempt == 0:
                    await asyncio.sleep(0.5)

        raise RuntimeError(f"La connexion avec Ollama a été interrompue : {last_error}") from last_error

    @staticmethod
    def _get_relevant(
        data: dict[str, Any],
    ) -> bool | None:
        """Lit le verdict ternaire de pertinence dans la réponse.

        Args:
            data: Données structurées lues ou produites par l’opération.

        Returns:
            Booléen, ou None si elle n’est pas disponible.

        Raises:
            ValueError: Le champ relevant doit être true, false ou null.
        """
        relevant = data.get("relevant")

        if relevant not in {
            True,
            False,
            None,
        }:
            raise ValueError("Le champ relevant doit être true, false ou null.")

        return relevant

    @staticmethod
    def _get_strings(
        value: Any,
    ) -> list[str]:
        """Extrait les chaînes exploitables d’une valeur produite par le modèle.

        Args:
            value: Valeur à normaliser, valider ou convertir.

        Returns:
            Liste des chaînes qui correspondent aux données soumises.
        """
        if not isinstance(value, list):
            return []

        return [str(item) for item in value]

    @staticmethod
    def _get_explanation(
        value: Any,
        *,
        fallback: str,
    ) -> str:
        """Lit l’explication textuelle disponible ou utilise le texte de repli.

        Args:
            value: Valeur à normaliser, valider ou convertir.
            fallback: Texte associé à « fallback ».
        """
        if not isinstance(value, str):
            return fallback

        explanation = " ".join(value.split()).strip()

        if not explanation:
            return fallback

        # Écarte certaines générations répétitives clairement corrompues.
        if re.search(
            r"(.{3,40})\1{2,}",
            explanation,
            flags=re.IGNORECASE,
        ):
            return fallback

        return explanation[:500]

    @staticmethod
    def _get_confidence(
        value: Any,
    ) -> AIConfidence:
        """Normalise le niveau de confiance retourné par le modèle.

        Args:
            value: Valeur à normaliser, valider ou convertir.

        Returns:
            Valeur trouvée à partir des paramètres fournis.
        """
        if value in {
            "low",
            "medium",
            "high",
        }:
            return value

        return "low"
