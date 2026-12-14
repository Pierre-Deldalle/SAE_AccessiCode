from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import aiohttp

from accessi_code.ai.analyzers._base import read_tristate
from accessi_code.ai.cache import AnalysisCache, make_key
from accessi_code.ai.clients.llm import OllamaLLM
from accessi_code.ai.clients.vlm import OllamaVLM
from accessi_code.ai.json_utils import parse_ai_json
from accessi_code.ai.prompts.images import (
    ALTERNATIVE_RELEVANCE_PROMPT,
    ALTERNATIVE_RULES,
    DETAILED_DESCRIPTION_PROMPT,
    IMAGE_ELEMENT_ROLE_PROMPT,
    IMAGE_INFORMATION_PROMPT,
    IMAGE_INFORMATION_ROLE_PROMPT,
    IMAGE_MAP_AREA_ROLE_PROMPT,
    IMAGE_PROFILE_PROMPT,
)
from accessi_code.ai.schemas import (
    AlternativeAnalysis,
    DescriptionAnalysis,
    ImageProfile,
    ImageRoleAnalysis,
    VisualObservation,
)
from accessi_code.ai.text_safety import clean_explanation, read_suggestion
from accessi_code.analysis.images import (
    DetailedDescription,
    ImageInfo,
    ImageMapAreaInfo,
)


class OllamaImageAnalyzer:
    """Combine les observations du modèle visuel et les jugements textuels utilisés pour les contrôles d’images."""

    def __init__(
        self,
        vlm: OllamaVLM,
        llm: OllamaLLM,
    ):
        """Initialise les données et dépendances de OllamaImageAnalyzer.

        Args:
            vlm: Client du modèle capable d’observer des images.
            llm: Client du modèle de langage.
        """
        self.vlm = vlm
        self.llm = llm

        # Une observation VLM et un profil par image, quel que soit le nombre de tests.
        self._visual_cache: AnalysisCache[VisualObservation] = AnalysisCache()
        self._profile_cache: AnalysisCache[ImageProfile] = AnalysisCache()
        self._alternative_cache: AnalysisCache[AlternativeAnalysis] = AnalysisCache()

    async def analyze_information_role(
        self,
        image: ImageInfo,
        *,
        prompt_template: str | None = None,
    ) -> ImageRoleAnalysis:
        """Détermine si l’image est porteuse d’information à partir de son contexte et de son observation.

        Args:
            image: Informations de l’image, avec sa source et son contexte.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Résultat produit pour les données fournies.
        """
        visual = await self.observe(image)

        template = IMAGE_INFORMATION_ROLE_PROMPT if prompt_template is None else prompt_template
        prompt = template.format(
            element_html=image.element_html,
            context=image.context_text,
            visual_observations=json.dumps(
                asdict(visual),
                ensure_ascii=False,
            ),
        )

        data = await self._generate_text_json(prompt)

        return self._build_role_analysis(data)

    async def analyze_element_information_role(
        self,
        element_html: str,
        context: str,
        *,
        prompt_template: str | None = None,
    ) -> ImageRoleAnalysis:
        """
        Analyse un role=img lorsque nous n'avons pas de fichier image
        directement exploitable.
        """
        template = IMAGE_ELEMENT_ROLE_PROMPT if prompt_template is None else prompt_template
        prompt = template.format(
            element_html=element_html,
            context=context,
        )

        data = await self._generate_text_json(prompt)

        return self._build_role_analysis(data)

    async def analyze_area_information_role(
        self,
        area: ImageMapAreaInfo,
        *,
        prompt_template: str | None = None,
    ) -> ImageRoleAnalysis:
        """Juge le rôle informatif d’une zone réactive en tenant compte de sa fonction et de l’image disponible.

        Args:
            area: Zone réactive avec ses attributs et, lorsqu’elle existe, son image.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Résultat produit pour les données fournies.
        """
        visual_payload: dict[str, Any] = {
            "available": False,
        }

        if area.image is not None:
            try:
                visual = await self.observe(area.image)

                visual_payload = {
                    "available": True,
                    **asdict(visual),
                }

            except Exception as error:
                visual_payload = {
                    "available": False,
                    "error": str(error),
                }

        template = IMAGE_MAP_AREA_ROLE_PROMPT if prompt_template is None else prompt_template
        prompt = template.format(
            area_html=area.element_html,
            href=area.href or "",
            shape=area.shape or "",
            coords=area.coords or "",
            context=area.context_text,
            visual_observations=json.dumps(
                visual_payload,
                ensure_ascii=False,
            ),
        )

        data = await self._generate_text_json(prompt)

        return self._build_role_analysis(data)

    async def analyze(
        self,
        image: ImageInfo,
        description: DetailedDescription,
        *,
        prompt_template: str | None = None,
    ) -> DescriptionAnalysis:
        """Évalue si une description détaillée restitue fidèlement les observations de l’image.

        Args:
            image: Informations de l’image, avec sa source et son contexte.
            description: Description à interpréter ou à associer au résultat.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Résultat produit pour les données fournies.

        Raises:
            ValueError: is_detailed_description doit être true, false ou null.
        """
        visual = await self.observe(image)

        template = DETAILED_DESCRIPTION_PROMPT if prompt_template is None else prompt_template
        prompt = template.format(
            image_role=visual.summary,
            description=description.content,
            context=image.context_text,
            visual_observations=json.dumps(
                asdict(visual),
                ensure_ascii=False,
            ),
        )

        data = await self._generate_text_json(prompt)

        is_detailed = data.get("is_detailed_description")

        if is_detailed not in {
            True,
            False,
            None,
        }:
            raise ValueError("is_detailed_description doit être true, false ou null.")

        relevant = data.get("relevant")

        if relevant not in {
            True,
            False,
            None,
        }:
            raise ValueError("relevant doit être true, false ou null.")

        if is_detailed is False:
            relevant = None

        explanation, corrupted = clean_explanation(data.get("explanation"))
        if corrupted:
            relevant = None
        confidence = "low" if corrupted else self._get_confidence(data.get("confidence"))
        return DescriptionAnalysis(
            relevant=relevant,
            explanation=explanation,
            is_detailed_description=is_detailed,
            missing_information=self._get_strings(data.get("missing_information")),
            contradictions=self._get_strings(data.get("contradictions")),
            uncertainties=self._get_strings(data.get("uncertainties")),
            confidence=confidence,
            suggestion=read_suggestion(data.get("suggestion")) if relevant is False and confidence != "low" else None,
        )

    async def observe(
        self,
        image: ImageInfo,
        *,
        prompt_template: str | None = None,
    ) -> VisualObservation:
        """
        Observation factuelle de l'image par le VLM (mise en cache).

        Raises:
            FileNotFoundError: si l'image n'est pas accessible.
        """
        image_input = await self._get_image_input(image)

        return await self._get_visual_observation(
            image,
            image_input,
            prompt_template=prompt_template,
        )

    async def profile(
        self,
        image: ImageInfo,
        *,
        prompt_template: str | None = None,
    ) -> ImageProfile:
        """
        Profil d'une image disposant d'un fichier exploitable.

        Le profil est calculé une seule fois par image et réutilisé
        par les critères 1.1 à 1.8.
        """
        key = make_key(
            "profile",
            prompt_template,
            image.image_path or image.src,
            image.element_html,
            image.context_text,
        )

        cached = self._profile_cache.get(key)

        if cached is not None:
            return cached

        visual = await self.observe(image)

        profile = await self._build_profile(
            image.element_html,
            image.context_text,
            json.dumps(asdict(visual), ensure_ascii=False),
            prompt_template=prompt_template,
        )

        self._profile_cache.set(key, profile)

        return profile

    async def profile_element(
        self,
        element_html: str,
        context: str,
        *,
        prompt_template: str | None = None,
    ) -> ImageProfile:
        """
        Profil d'une image sans fichier exploitable (svg en ligne,
        canvas, role="img"…), établi à partir du HTML et du contexte.
        """
        key = make_key("profile_element", prompt_template, element_html, context)

        cached = self._profile_cache.get(key)

        if cached is not None:
            return cached

        profile = await self._build_profile(
            element_html,
            context,
            json.dumps({"available": False}, ensure_ascii=False),
            prompt_template=prompt_template,
        )

        self._profile_cache.set(key, profile)

        return profile

    async def analyze_alternative(
        self,
        *,
        element_html: str,
        alternative: str,
        context: str,
        image: ImageInfo | None = None,
        mode: str = "alternative",
        prompt_template: str | None = None,
    ) -> AlternativeAnalysis:
        """
        Compare une alternative textuelle au contenu de l'image.

        mode :
            "alternative" pour RGAA 1.3 (pertinence et concision),
            "captcha" pour RGAA 1.4 (nature et fonction du CAPTCHA).

        Sans fichier image, seul le HTML et le contexte sont transmis :
        le modèle doit alors répondre null s'il ne peut pas conclure.
        """
        rule = ALTERNATIVE_RULES.get(mode)

        if rule is None:
            raise ValueError(f"Mode d'analyse d'alternative inconnu : {mode}")

        key = make_key(
            "alternative",
            prompt_template,
            mode,
            image.image_path or image.src if image is not None else None,
            element_html,
            alternative,
            context,
        )

        cached = self._alternative_cache.get(key)

        if cached is not None:
            return cached

        visual_payload: dict[str, Any] = {"available": False}

        if image is not None:
            visual = await self.observe(image)
            visual_payload = {"available": True, **asdict(visual)}

        template = ALTERNATIVE_RELEVANCE_PROMPT if prompt_template is None else prompt_template
        prompt = template.format(
            rule=rule,
            element_html=element_html,
            alternative=alternative,
            context=context,
            visual_observations=json.dumps(visual_payload, ensure_ascii=False),
        )

        data = await self._generate_text_json(prompt)

        relevant = read_tristate(data, "relevant")
        concise = read_tristate(data, "concise")
        explanation, corrupted = clean_explanation(data.get("explanation"))
        confidence = "low" if corrupted else self._get_confidence(data.get("confidence"))

        analysis = AlternativeAnalysis(
            relevant=None if corrupted else relevant,
            concise=None if corrupted else concise,
            explanation=explanation,
            missing_information=self._get_strings(data.get("missing_information")),
            uncertainties=self._get_strings(data.get("uncertainties")),
            confidence=confidence,
            suggestion=read_suggestion(data.get("suggestion"))
            if confidence != "low" and (relevant is False or concise is False)
            else None,
        )

        self._alternative_cache.set(key, analysis)

        return analysis

    async def _build_profile(
        self,
        element_html: str,
        context: str,
        visual_observations: str,
        *,
        prompt_template: str | None = None,
    ) -> ImageProfile:
        """Établit le profil RGAA à partir du HTML, du contexte et des observations disponibles.

        Args:
            element_html: Fragment HTML de l’élément soumis à l’analyse.
            context: Contexte d’audit contenant la page et les ressources disponibles.
            visual_observations: Description produite par l’observation visuelle de l’image.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Résultat produit pour les données fournies.
        """
        template = IMAGE_PROFILE_PROMPT if prompt_template is None else prompt_template
        prompt = template.format(
            element_html=element_html,
            context=context,
            visual_observations=visual_observations,
        )

        data = await self._generate_text_json(prompt)

        flags = {
            name: read_tristate(data, name)
            for name in (
                "information_bearing",
                "is_captcha",
                "contains_text",
                "needs_detailed_description",
                "text_replaceable",
            )
        }

        explanation, corrupted = clean_explanation(data.get("explanation"))

        if corrupted:
            flags = dict.fromkeys(flags)

        text_content = data.get("text_content")

        return ImageProfile(
            **flags,
            explanation=explanation,
            text_content=" ".join(text_content.split()) if isinstance(text_content, str) else "",
            uncertainties=self._get_strings(data.get("uncertainties")),
            confidence="low" if corrupted else self._get_confidence(data.get("confidence")),
        )

    async def _get_image_input(
        self,
        image: ImageInfo,
    ) -> str | bytes:
        """Résout la donnée d’image que le modèle de vision doit recevoir.

        Args:
            image: Informations de l’image, avec sa source et son contexte.

        Returns:
            Valeur trouvée à partir des paramètres fournis.
        """
        if image.image_data:
            return image.image_data

        if image.image_path:
            path = Path(image.image_path)

            if path.is_file():
                return str(path)

        parsed_url = urlparse(image.src)

        if parsed_url.scheme in {
            "http",
            "https",
        }:
            timeout = aiohttp.ClientTimeout(total=30)

            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(image.src) as response:
                    if response.status != 200:
                        raise RuntimeError(f"Impossible de charger l'image ({response.status}).")

                    return await response.read()

        raise FileNotFoundError(f"Image HTML introuvable : {image.src}")

    async def _get_visual_observation(
        self,
        image: ImageInfo,
        image_input: str | bytes,
        *,
        prompt_template: str | None = None,
    ) -> VisualObservation:
        """Obtient une description visuelle ou réutilise celle mise en cache pour ce gabarit.

        Args:
            image: Informations de l’image, avec sa source et son contexte.
            image_input: Chemin ou octets de l’image remis au modèle de vision.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Valeur trouvée à partir des paramètres fournis.
        """
        cache_key = make_key("visual", prompt_template, image.image_path or image.src or str(id(image_input)))

        cached = self._visual_cache.get(cache_key)

        if cached is not None:
            return cached

        prompt = IMAGE_INFORMATION_PROMPT if prompt_template is None else prompt_template.format()
        data = await self._generate_visual_json(image_input, prompt=prompt)

        visual = VisualObservation(
            summary=clean_explanation(data.get("summary"))[0],
            important_information=self._get_strings(data.get("important_information")),
            uncertainties=self._get_strings(data.get("uncertainties")),
        )

        self._visual_cache.set(cache_key, visual)

        return visual

    async def _generate_visual_json(
        self,
        image_input: str | bytes,
        *,
        prompt: str,
    ) -> dict[str, Any]:
        """Demande au modèle visuel une observation et interprète sa réponse JSON.

        Args:
            image_input: Chemin ou octets de l’image remis au modèle de vision.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        strict_prompt = f"{prompt}\n\nIMPORTANT : retourne uniquement un objet JSON valide."

        last_error: Exception | None = None

        for prompt in (
            prompt,
            strict_prompt,
        ):
            try:
                response = await self._generate_vlm_with_retry(
                    prompt,
                    image_input,
                )

                return parse_ai_json(response)

            except ValueError as error:
                last_error = error

        raise ValueError(f"Réponse JSON VLM inexploitable : {last_error}")

    async def _generate_text_json(
        self,
        prompt: str,
    ) -> dict[str, Any]:
        """Demande au modèle textuel un jugement et interprète sa réponse JSON.

        Args:
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        strict_prompt = f"{prompt}\n\nIMPORTANT : retourne uniquement un objet JSON valide."

        last_error: Exception | None = None

        for candidate in (
            prompt,
            strict_prompt,
        ):
            try:
                response = await self._generate_llm_with_retry(candidate)

                return parse_ai_json(response)

            except ValueError as error:
                last_error = error

        raise ValueError(f"Réponse JSON LLM inexploitable : {last_error}")

    async def _generate_vlm_with_retry(
        self,
        prompt: str,
        image_input: str | bytes,
    ) -> str:
        """Soumet l’image et le prompt au modèle visuel avec reprise sur les erreurs prévues.

        Args:
            prompt: Texte de la consigne adressée au modèle.
            image_input: Chemin ou octets de l’image remis au modèle de vision.

        Returns:
            Texte prêt à être utilisé par l’appelant.
        """
        last_error: Exception | None = None

        for attempt in range(2):
            try:
                return await self.vlm.generate(
                    prompt,
                    image=image_input,
                    format="json",
                    max_tokens=800,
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

        raise RuntimeError(
            f"La connexion avec Ollama a été interrompue pendant l'analyse visuelle : {last_error}"
        ) from last_error

    async def _generate_llm_with_retry(
        self,
        prompt: str,
    ) -> str:
        """Soumet le prompt au modèle textuel avec reprise sur les erreurs prévues.

        Args:
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Texte prêt à être utilisé par l’appelant.
        """
        last_error: Exception | None = None

        for attempt in range(2):
            try:
                return await self.llm.generate(
                    prompt,
                    format="json",
                    max_tokens=800,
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

        raise RuntimeError(
            f"La connexion avec Ollama a été interrompue pendant l'analyse textuelle : {last_error}"
        ) from last_error

    @staticmethod
    def _build_role_analysis(
        data: dict[str, Any],
    ) -> ImageRoleAnalysis:
        """Convertit les champs JSON en résultat d’analyse du rôle informatif.

        Args:
            data: Données structurées lues ou produites par l’opération.

        Returns:
            Résultat produit pour les données fournies.

        Raises:
            ValueError: information_bearing doit être true, false ou null.
        """
        information_bearing = data.get("information_bearing")

        if information_bearing not in {
            True,
            False,
            None,
        }:
            raise ValueError("information_bearing doit être true, false ou null.")

        explanation, corrupted = clean_explanation(data.get("explanation"))
        return ImageRoleAnalysis(
            information_bearing=None if corrupted else information_bearing,
            explanation=explanation,
            uncertainties=OllamaImageAnalyzer._get_strings(data.get("uncertainties")),
            confidence="low" if corrupted else OllamaImageAnalyzer._get_confidence(data.get("confidence")),
        )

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
        if not isinstance(
            value,
            list,
        ):
            return []

        return [str(item) for item in value]

    @staticmethod
    def _get_confidence(
        value: Any,
    ) -> str:
        """Normalise le niveau de confiance retourné par le modèle.

        Args:
            value: Valeur à normaliser, valider ou convertir.

        Returns:
            Texte prêt à être utilisé par l’appelant.
        """
        if value in {
            "low",
            "medium",
            "high",
        }:
            return value

        return "low"
