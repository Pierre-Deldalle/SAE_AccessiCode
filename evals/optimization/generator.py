from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp

from accessi_code.ai.clients.llm import OllamaLLM
from accessi_code.ai.json_utils import parse_ai_json
from evals.optimization.models import (
    GeneratedPromptCandidate,
)
from evals.prompts.templates import normalize_prompt_template
from evals.tasks.spec import PromptOptimizationSpec

OPTIMIZER_PROMPT = """
Tu dois améliorer un prompt utilisé par AccessiCode pour la tâche suivante :

{description}

Tu reçois le prompt de production et des cas représentatifs issus de TRAIN.
Produis UN SEUL prompt complet et autonome. Réduis les erreurs observées et
préserve les comportements déjà corrects.

STRATÉGIE POUR CE CANDIDAT :
{strategy}

VARIABLES À CONSERVER :
{required_variables}

CONTRAT DE SORTIE DU PROMPT CANDIDAT :
{output_contract}

RÈGLES PROPRES À LA TÂCHE :
{rules}

Déduis des règles générales à partir des exemples de TRAIN. Ne recopie ni leurs
identifiants, ni leurs phrases, ni leurs valeurs, ni leurs noms propres. Ne crée
pas d'exception ou de règle fondée sur un cas particulier. Reste concis et évite
les répétitions. Utilise les variables déclarées telles quelles. AccessiCode
échappe les accolades littérales pour Python str.format().

Voici le contexte issu exclusivement du dataset TRAIN :

{optimization_context}

{retry_instruction}

Réponds uniquement avec un objet JSON de la forme suivante :

{{
  "prompt": "prompt complet"
}}

Aucun Markdown, commentaire ou champ supplémentaire.
""".strip()


class PromptGenerationError(ValueError):
    """Signale un échec de génération et conserve la réponse du modèle et les motifs de rejet disponibles."""

    def __init__(
        self,
        message: str,
        *,
        raw_response: str,
        parsed_data: dict[str, Any] | None = None,
        rejection_reasons: list[str] | None = None,
    ):
        """Initialise les données et dépendances de PromptGenerationError.

        Args:
            message: Message explicatif à associer à l’observation ou à l’état affiché.
            raw_response: Réponse textuelle du modèle avant parsing.
            parsed_data: Données déjà extraites de la réponse au moment de l’échec.
            rejection_reasons: Motifs de rejet relevés pendant la génération ou la validation.
        """
        super().__init__(message)

        self.raw_response = raw_response

        self.parsed_data = parsed_data

        self.rejection_reasons = rejection_reasons or []


class PromptCandidateGenerator:
    """Produit des variantes de prompt respectant les paramètres et le contrat de sortie de la tâche."""

    def __init__(
        self,
        llm: OllamaLLM,
    ):
        """Initialise les données et dépendances de PromptCandidateGenerator.

        Args:
            llm: Client du modèle de langage.
        """
        self.llm = llm

    async def generate(
        self,
        *,
        spec: PromptOptimizationSpec,
        optimization_context: dict[str, Any],
        candidate_count: int = 3,
    ) -> list[GeneratedPromptCandidate]:
        """Demande au modèle les candidats et vérifie leur structure avant de les transmettre à l’optimiseur.

        Args:
            spec: Description de la tâche, des variables et du format attendu du modèle.
            optimization_context: Métriques et exemples tirés du jeu TRAIN.
            candidate_count: Nombre de variantes à demander au générateur.

        Returns:
            Liste des candidats générés et validés, chacun avec son gabarit et sa stratégie.

        Raises:
            ValueError: candidate_count doit être supérieur ou égal à 1.
        """
        if candidate_count < 1:
            raise ValueError("candidate_count doit être supérieur ou égal à 1.")

        candidates: list[GeneratedPromptCandidate] = []

        seen_templates: set[str] = set()

        raw_responses: list[str] = []

        parsed_responses: dict[
            str,
            Any,
        ] = {}

        rejection_reasons: list[str] = []

        context_json = json.dumps(
            optimization_context,
            ensure_ascii=False,
            indent=2,
        )
        required_variables = ", ".join(f"{{{name}}}" for name in spec.required_variables) or "Aucune."

        for index in range(candidate_count):
            candidate_name = f"candidate_{index + 1:03d}"

            strategy = (
                spec.candidate_strategies[index]
                if index < len(spec.candidate_strategies)
                else "Choisis une approche complémentaire pour corriger les erreurs et préserver les bons résultats."
            )

            candidate_created = False

            #
            # Deux tentatives maximum pour un candidat.
            #
            # _generate_json possède déjà son propre retry
            # pour les erreurs JSON/réseau.
            #
            # Ici, cette boucle sert aux réponses valides
            # mais inutilisables : prompt absent, vide
            # ou dupliqué.
            #
            for candidate_attempt in range(2):
                if candidate_attempt == 0:
                    retry_instruction = ""
                else:
                    retry_instruction = """
    ATTENTION :
    La tentative précédente pour ce candidat était
    inexploitable ou trop proche d'un candidat déjà généré.

    Produis cette fois un prompt complet, valide et
    réellement différent, tout en respectant la stratégie.
    """.strip()

                prompt = OPTIMIZER_PROMPT.format(
                    description=spec.description,
                    required_variables=required_variables,
                    output_contract=spec.output_contract,
                    rules=spec.rules,
                    strategy=strategy,
                    optimization_context=(context_json),
                    retry_instruction=(retry_instruction),
                )

                try:
                    data, raw_response = await self._generate_json(
                        prompt,
                        max_tokens=1500,
                    )

                except RuntimeError as error:
                    rejection_reasons.append((f"{candidate_name} (tentative {candidate_attempt + 1}) : {error}"))

                    continue

                raw_responses.append(
                    (f"===== {candidate_name} / tentative {candidate_attempt + 1} =====\n{raw_response}")
                )

                parsed_responses[(f"{candidate_name}_attempt_{candidate_attempt + 1}")] = data

                template = data.get("prompt")

                if not isinstance(
                    template,
                    str,
                ):
                    rejection_reasons.append(
                        (
                            f"{candidate_name} "
                            f"(tentative "
                            f"{candidate_attempt + 1}) : "
                            "aucun champ 'prompt' "
                            "contenant une chaîne."
                        )
                    )

                    continue

                template = template.strip()

                if not template:
                    rejection_reasons.append(
                        (f"{candidate_name} (tentative {candidate_attempt + 1}) : le prompt est vide.")
                    )

                    continue

                template = normalize_prompt_template(template, spec.required_variables)

                if template in seen_templates:
                    rejection_reasons.append(
                        (f"{candidate_name} (tentative {candidate_attempt + 1}) : prompt dupliqué.")
                    )

                    continue

                seen_templates.add(template)

                candidates.append(
                    GeneratedPromptCandidate(
                        name=candidate_name,
                        template=template,
                        rationale="",
                    )
                )

                candidate_created = True

                break

            if not candidate_created:
                details = "\n".join(f"- {reason}" for reason in rejection_reasons)

                raise PromptGenerationError(
                    (
                        "L'optimiseur n'a pas réussi "
                        "à produire tous les prompts "
                        "candidats demandés.\n"
                        f"Échec sur {candidate_name}." + (f"\n{details}" if details else "")
                    ),
                    raw_response=("\n\n".join(raw_responses)),
                    parsed_data=(parsed_responses),
                    rejection_reasons=(rejection_reasons),
                )

        return candidates

    async def _generate_json(
        self,
        prompt: str,
        *,
        max_tokens: int,
    ) -> tuple[
        dict[str, Any],
        str,
    ]:
        """Interroge le modèle avec un budget de sortie défini pour obtenir le JSON du candidat.

        Args:
            prompt: Texte de la consigne adressée au modèle.
            max_tokens: Budget maximal de tokens pour la réponse.

        Returns:
            Objet JSON décodé et texte brut de la réponse.
        """
        last_error: Exception | None = None

        for attempt in range(2):
            try:
                response = await self.llm.generate(
                    prompt,
                    format="json",
                    max_tokens=max_tokens,
                    temperature=0,
                )

                data = parse_ai_json(response)

                return (
                    data,
                    response,
                )

            except (
                ValueError,
                aiohttp.ClientError,
                OSError,
                asyncio.TimeoutError,
            ) as error:
                last_error = error

                if attempt == 0:
                    await asyncio.sleep(0.5)

        raise RuntimeError(
            f"Impossible d'obtenir une réponse JSON exploitable de l'optimiseur : {last_error}"
        ) from last_error
