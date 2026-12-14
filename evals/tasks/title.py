from __future__ import annotations

from dataclasses import asdict
from typing import Any

from accessi_code.ai.analyzers.page_analyzer import (
    OllamaPageAnalyzer,
)
from accessi_code.ai.prompts.page import TITLE_PROMPT
from evals.models.case import EvalCase
from evals.tasks.base import TernaryEvalTask
from evals.tasks.spec import PromptOptimizationSpec

CANDIDATE_STRATEGIES = (
    """
Adopte une stratégie équilibrée.

Cherche à améliorer globalement :
- l'exactitude de relevant ;
- la distinction entre true, false et null ;
- la conservation des comportements déjà corrects.

Évite de surcorriger une catégorie d'erreurs au détriment des autres.
""".strip(),
    """
Concentre particulièrement ce candidat sur la gestion des preuves
insuffisantes.

Le prompt doit aider le modèle à distinguer :
- une contradiction réelle, qui peut justifier false ;
- une correspondance claire, qui peut justifier true ;
- une absence réelle d'informations suffisantes, qui doit conduire à null.

Évite les verdicts forcés lorsque le contenu est incomplet, ambigu,
corrompu, principalement constitué de navigation ou encore en chargement,
sans pour autant utiliser null lorsqu'une conclusion est clairement possible.
""".strip(),
    """
Concentre particulièrement ce candidat sur la calibration de confidence
et la prévention des erreurs critiques.

Le prompt doit :
- encourager high uniquement lorsque les preuves sont réellement fortes ;
- éviter une confiance élevée lorsqu'il existe une contradiction,
  une ambiguïté ou une information insuffisante ;
- conserver une confiance élevée sur les cas clairement déterminables ;
- ne pas confondre incertitude sur relevant et manque total de confiance
  dans le verdict choisi.
""".strip(),
)


TITLE_OPTIMIZATION_SPEC = PromptOptimizationSpec(
    description="Déterminer si le titre HTML d'une page permet d'identifier correctement son contenu.",
    required_variables=("title", "heading", "content"),
    output_contract="""
Demande uniquement un objet JSON contenant exactement ces champs :
- relevant : true si le titre est pertinent, false si une inadéquation est claire,
  null si les informations ne permettent réellement pas de conclure ;
- explanation : une chaîne courte ;
- contradictions et uncertainties : deux listes ;
- confidence : "low", "medium" ou "high" ;
- suggestion : le texte exact du titre corrigé si relevant est false, la confiance
  est medium ou high et les informations le permettent ; sinon null.
""".strip(),
    rules="""
Un titre doit identifier le contenu spécifique de la page. Un thème commun ou le seul
nom du site peut être insuffisant. Détecte les différences importantes portant sur une
action, une étape, un état, un identifiant, une date, une pagination ou une ressource.
Évalue la correspondance avec le contenu, y compris lorsqu'un titre décrit l'état
réel de la page (par exemple une page d'erreur).

Ne force pas de verdict si les éléments sont trop incomplets, ambigus, corrompus,
principalement constitués de navigation ou encore en cours de chargement.
Utilise un verdict lorsque les preuves permettent de conclure.

La confiance porte sur la valeur choisie pour relevant. Un verdict null peut avoir
une confiance élevée lorsque l'insuffisance des informations est claire.
Évite surtout les verdicts incorrects avec une confiance élevée.
""".strip(),
    candidate_strategies=CANDIDATE_STRATEGIES,
)


class TitleEvalTask(TernaryEvalTask):
    """
    Évalue la qualité de
    OllamaPageAnalyzer.analyze_title().
    """

    name = "title"
    decision_key = "relevant"
    production_prompt_template = TITLE_PROMPT
    optimization_spec = TITLE_OPTIMIZATION_SPEC

    def __init__(
        self,
        page_analyzer: OllamaPageAnalyzer,
    ):
        """Initialise les données et dépendances de TitleEvalTask.

        Args:
            page_analyzer: Analyseur qui juge le titre et la langue de la page.
        """
        self.page_analyzer = page_analyzer

    def format_case_for_optimization(self, case: EvalCase) -> dict[str, Any]:
        """Extrait les données du cas qui peuvent servir à expliquer le problème au générateur.

        Args:
            case: Cas contenant les entrées et le résultat attendu.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        return {name: case.input_data[name] for name in self.optimization_spec.required_variables}

    async def execute(
        self,
        case: EvalCase,
        *,
        prompt_template: str | None = None,
    ) -> dict[str, Any]:
        """Interroge l’analyseur sur le titre, le titre principal et le contenu du cas.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        title = self._get_string(
            case,
            "title",
        )

        heading = self._get_string(
            case,
            "heading",
        )

        content = self._get_string(
            case,
            "content",
        )

        analysis = await self.page_analyzer.analyze_title(
            title=title,
            heading=heading,
            content=content,
            prompt_template=prompt_template,
        )

        return asdict(analysis)
