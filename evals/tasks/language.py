from dataclasses import asdict
from typing import Any

from accessi_code.ai.analyzers.page_analyzer import OllamaPageAnalyzer
from accessi_code.ai.prompts.page import LANGUAGE_PROMPT
from evals.models.case import EvalCase
from evals.tasks.base import TernaryEvalTask
from evals.tasks.spec import PromptOptimizationSpec

LANGUAGE_OPTIMIZATION_SPEC = PromptOptimizationSpec(
    description="Déterminer si la langue déclarée correspond à la langue du contenu principal de la page.",
    required_variables=("lang", "content"),
    output_contract="""
Demande uniquement un objet JSON contenant exactement ces champs :
- relevant : true si la langue déclarée correspond au contenu, false si le contenu
  est clairement dans une autre langue, null si les preuves sont insuffisantes ;
- detected_language : une chaîne indiquant le code de la langue principale détectée,
  ou une chaîne vide lorsque le contenu ne permet pas d'en identifier une ;
- explanation : une chaîne courte ;
- uncertainties : une liste ;
- confidence : "low", "medium" ou "high" ;
- suggestion : indiquer le code de langue à utiliser si relevant est false et
  la confiance est medium ou high ; sinon null.
""".strip(),
    rules="""
Le code déclaré est fourni par un contrôle distinct. La tâche compare sa langue
au contenu principal. Un sous-tag régional ne suffit pas à établir une divergence.
Identifie la langue par la syntaxe et le vocabulaire du texte. Les noms propres,
chiffres, emprunts, extraits de code et libellés isolés constituent peu de preuves.
Des passages secondaires dans une autre langue ne suffisent pas à écarter une langue
principale identifiable. Si le texte est trop pauvre, ambigu ou réparti entre
plusieurs langues sans dominante identifiable, utilise null. La confiance porte
sur le verdict, y compris quand l'insuffisance des indices est claire.
""".strip(),
    candidate_strategies=(
        "Améliore la comparaison entre le code déclaré et les indices linguistiques du contenu, "
        "y compris lorsque le code comprend une variante régionale.",
        "Travaille les cas courts ou multilingues. Distingue une langue principale observable "
        "des cas où les indices sont réellement insuffisants.",
        "Calibre la confiance selon la qualité des indices et limite les verdicts forcés "
        "sur des noms propres, des termes partagés ou du texte technique.",
    ),
)


class LanguageEvalTask(TernaryEvalTask):
    """Évalue l'analyse sémantique de langue utilisée par le test RGAA 8.4.1."""

    name = "language"
    production_prompt_template = LANGUAGE_PROMPT
    optimization_spec = LANGUAGE_OPTIMIZATION_SPEC

    def __init__(self, page_analyzer: OllamaPageAnalyzer):
        """Initialise les données et dépendances de LanguageEvalTask.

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
        return {name: self._get_string(case, name) for name in self.optimization_spec.required_variables}

    async def execute(self, case: EvalCase, *, prompt_template: str | None = None) -> dict[str, Any]:
        """Interroge l’analyseur sur la langue déclarée et le contenu du cas.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt_template: Gabarit de remplacement pour cet appel, ou None pour le prompt de production.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        analysis = await self.page_analyzer.analyze_language(
            lang=self._get_string(case, "lang"),
            content=self._get_string(case, "content"),
            prompt_template=prompt_template,
        )
        return asdict(analysis)
