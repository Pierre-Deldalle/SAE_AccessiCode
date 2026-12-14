from dataclasses import asdict

from accessi_code.ai.prompts.relevance import RELEVANCE_BATCH_PROMPT
from accessi_code.ai.prompts.sensory import SENSORY_BATCH_PROMPT
from accessi_code.ai.prompts.structure import HEADING_HIERARCHY_PROMPT, STRUCTURE_BATCH_PROMPT
from accessi_code.ai.schemas import RelevanceItem, SensoryCandidate, StructureCandidate
from accessi_code.service.audit_services import AuditServices
from evals.models.case import EvalCase
from evals.tasks.analyzer import DecisionFieldsTask, SingleDecisionTask
from evals.tasks.base import EvalTask

SENSORY_FIELDS = ("conveys_information", "relies_only_on_sensory", "alternative_relevant")
SENSORY_CONTRACT = (
    "conveys_information, relies_only_on_sensory et alternative_relevant (true, false ou null), "
    "characteristics (liste), explanation, uncertainties (liste) et confidence (low, medium ou high). "
    "Si la règle injectée demande suggestion, conserve ce champ et ses conditions. "
    "Propose uniquement une correction étayée par les informations fournies, sinon null."
)
BATCH_CONTRACT = (
    "Un objet JSON avec results, une liste contenant un objet avec le même id pour chaque entrée. Champs : "
)


def build_text_tasks(services: AuditServices) -> list[EvalTask]:
    """Associe les gabarits de texte aux analyseurs disponibles dans les services d’audit.

    Args:
        services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

    Returns:
        Liste des éléments qui correspondent aux données soumises.
    """

    async def relevance(case: EvalCase, prompt: str | None) -> dict:
        """Soumet les éléments du cas à l’analyse de pertinence adaptée à son mode.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        items = [RelevanceItem(**item) for item in case.input_data["items"]]
        results = await services.text_relevance_analyzer.analyze_relevance(
            case.input_data["kind"], items, prompt_template=prompt
        )
        return {"items": [asdict(result) for result in results]}

    async def structure(case: EvalCase, prompt: str | None) -> dict:
        """Soumet le lot à l’analyse de structure et conserve l’ordre des résultats.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        items = [StructureCandidate(**item) for item in case.input_data["items"]]
        results = await services.structure_analyzer.classify_candidates(
            case.input_data["kind"], items, prompt_template=prompt
        )
        return {"items": [asdict(result) for result in results]}

    async def sensory(case: EvalCase, prompt: str | None) -> dict:
        """Évalue les indices sensoriels des éléments textuels du lot.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        items = [SensoryCandidate(**item) for item in case.input_data["items"]]
        results = await services.sensory_analyzer.analyze_texts(case.input_data["kind"], items, prompt_template=prompt)
        return {"items": [asdict(result) for result in results]}

    async def hierarchy(case: EvalCase, prompt: str | None) -> dict:
        """Évalue la cohérence du plan de titres et des points d’attention fournis.

        Args:
            case: Cas contenant les entrées et le résultat attendu.
            prompt: Texte de la consigne adressée au modèle.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        return asdict(
            await services.structure_analyzer.analyze_heading_hierarchy(
                case.input_data["outline"], case.input_data["suspicious"], prompt_template=prompt
            )
        )

    tasks: list[EvalTask] = []
    if services.text_relevance_analyzer is not None:
        tasks.append(
            DecisionFieldsTask(
                "text_relevance",
                RELEVANCE_BATCH_PROMPT,
                "Juger la pertinence de textes pour différents contrôles RGAA.",
                BATCH_CONTRACT + "relevant (true, false ou null), explanation, problems, uncertainties, confidence. "
                "Conserve les variables de suggestion injectées. Quand le mode demande suggestion, propose "
                "la correction demandée à partir des informations fournies, ou null.",
                "Applique la règle et le type d'élément injectés, sans spécialiser le gabarit à un seul type. "
                "Évalue chaque élément à partir du contexte et des détails fournis, en conservant ses identifiants.",
                relevance,
                fields=("relevant",),
                batched=True,
            )
        )
    if services.structure_analyzer is not None:
        tasks.extend(
            [
                DecisionFieldsTask(
                    "structure_candidates",
                    STRUCTURE_BATCH_PROMPT,
                    "Déterminer si des passages remplissent une fonction structurelle ou de statut.",
                    BATCH_CONTRACT + "should_be_marked (true, false ou null), explanation, uncertainties, confidence. "
                    "Pour presentation_quote, ajoute suggestion selon la règle injectée, avec une correction "
                    "si should_be_marked vaut false et la confiance est medium ou high, sinon null.",
                    "Applique la règle injectée et distingue les indices de rôle sémantique ou de statut dynamique "
                    "des ressemblances seulement visuelles. Préserve l'identifiant de chaque élément.",
                    structure,
                    fields=("should_be_marked",),
                    batched=True,
                ),
                SingleDecisionTask(
                    "heading_hierarchy",
                    HEADING_HIERARCHY_PROMPT,
                    "Évaluer la cohérence de la hiérarchie des titres.",
                    "Un objet JSON avec relevant (true, false ou null), explanation, "
                    "problems, uncertainties et confidence.",
                    "Juge les relations entre sections dans le plan fourni. Un saut de niveau est un indice. "
                    "Abstiens-toi si le sens des sections ne peut pas être déterminé.",
                    hierarchy,
                ),
            ]
        )
    if services.sensory_analyzer is not None:
        tasks.append(
            DecisionFieldsTask(
                "sensory_text",
                SENSORY_BATCH_PROMPT,
                "Évaluer l’information transmise par la couleur, la forme, la taille ou la position dans le texte.",
                BATCH_CONTRACT + SENSORY_CONTRACT,
                "Distingue décoration, information transmise et information disponible par un autre moyen. "
                "Relie les trois décisions selon leur applicabilité et conserve tous les identifiants.",
                sensory,
                fields=SENSORY_FIELDS,
                batched=True,
            )
        )
    return tasks
