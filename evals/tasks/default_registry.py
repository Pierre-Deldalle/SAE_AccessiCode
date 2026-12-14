from __future__ import annotations

from accessi_code.ai.analyzers.page_analyzer import OllamaPageAnalyzer
from accessi_code.service.audit_services import AuditServices
from evals.tasks.images import build_image_tasks
from evals.tasks.language import LanguageEvalTask
from evals.tasks.registry import EvalTaskRegistry
from evals.tasks.text import build_text_tasks
from evals.tasks.title import TitleEvalTask


def build_default_eval_registry(
    services: AuditServices,
) -> EvalTaskRegistry:
    """
    Construit le registre des fonctionnalités IA évaluables.
    """
    if services.page_analyzer is None:
        raise RuntimeError("Impossible de construire les évaluations de page : aucun page_analyzer n'est disponible.")

    if not isinstance(
        services.page_analyzer,
        OllamaPageAnalyzer,
    ):
        raise TypeError("Le page_analyzer doit être une instance de OllamaPageAnalyzer.")

    return EvalTaskRegistry(
        [
            TitleEvalTask(services.page_analyzer),
            LanguageEvalTask(services.page_analyzer),
            *build_text_tasks(services),
            *build_image_tasks(services),
        ]
    )
