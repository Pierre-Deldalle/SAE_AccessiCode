from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from accessi_code.ai.clients.llm import OllamaLLM
from accessi_code.config import settings
from accessi_code.service.default_services import (
    build_default_audit_services,
)
from evals.comparison.comparator import (
    PromptComparator,
)
from evals.datasets.loader import (
    load_eval_cases,
)
from evals.optimization.context import (
    OptimizationContextBuilder,
)
from evals.optimization.generator import (
    PromptCandidateGenerator,
)
from evals.optimization.optimizer import (
    PromptOptimizer,
)
from evals.optimization.storage import (
    PromptCandidateStore,
)
from evals.runners.runner import EvalRunner
from evals.selection.models import (
    PromptSelectionResult,
)
from evals.selection.selector import (
    PromptSelector,
)
from evals.tasks.default_registry import (
    build_default_eval_registry,
)

EVALS_ROOT = Path(__file__).resolve().parent


def parse_args() -> argparse.Namespace:
    """Déclare les options de la commande et lit les arguments fournis.

    Returns:
        Arguments lus pour la commande.
    """
    parser = argparse.ArgumentParser(description=("Génère et évalue automatiquement des prompts candidats."))

    parser.add_argument(
        "task",
        help="Tâche IA à optimiser, par exemple title.",
    )

    parser.add_argument(
        "--candidates",
        type=int,
        default=3,
        help="Nombre de candidats à demander à l'optimiseur.",
    )

    parser.add_argument(
        "--concurrency",
        type=int,
        default=2,
        help=("Nombre maximal d'appels IA exécutés simultanément."),
    )

    parser.add_argument(
        "--evaluation-model",
        type=str,
        default=None,
        help=(
            "Modèle textuel Ollama dont le prompt doit être évalué et optimisé. Par défaut, utilise settings.LLM_MODEL."
        ),
    )

    parser.add_argument(
        "--evaluation-vlm-model",
        help="Modèle visuel Ollama évalué (par défaut : VLM_MODEL).",
    )
    parser.add_argument(
        "--optimizer-model",
        type=str,
        default=None,
        help=("Modèle Ollama utilisé pour générer les prompts candidats. Par défaut, utilise settings.VLM_MODEL."),
    )

    return parser.parse_args()


def print_result(result) -> None:
    """Affiche les performances du prompt de production et de chaque candidat.

    Args:
        result: Résultat de l’exécution à présenter ou à exploiter.
    """
    print()
    print("=" * 70)
    print("ACCESSICODE PROMPT OPTIMIZATION")
    print("=" * 70)

    print(f"Task              : {result.task_name}")

    print(f"Run               : {result.run_id}")

    print(f"Output            : {result.output_directory}")

    print()

    print(
        "Production TRAIN  : "
        f"{result.baseline_train_report.accuracy * 100:.2f}% "
        f"| "
        f"{result.baseline_train_report.average_decision_score:.2f}/100"
    )

    print(
        "Production VALID. : "
        f"{result.baseline_validation_report.accuracy * 100:.2f}% "
        f"| "
        f"{result.baseline_validation_report.average_decision_score:.2f}/100"
    )

    for evaluation in result.candidates:
        candidate = evaluation.candidate

        train_comparison = evaluation.train_comparison

        validation_comparison = evaluation.validation_comparison

        print()
        print("-" * 70)

        print(f"{candidate.name}")

        if candidate.rationale:
            print(f"Strategy          : {candidate.rationale}")

        print(
            "TRAIN score       : "
            f"{evaluation.train_report.average_decision_score:.2f}/100 "
            f"({train_comparison.score_delta:+.2f})"
        )

        print(
            "TRAIN accuracy    : "
            f"{evaluation.train_report.accuracy * 100:.2f}% "
            f"({train_comparison.accuracy_delta * 100:+.2f})"
        )

        print(f"TRAIN regressions : {len(train_comparison.regressions)}")

        print(
            "VALID score       : "
            f"{evaluation.validation_report.average_decision_score:.2f}/100 "
            f"({validation_comparison.score_delta:+.2f})"
        )

        print(
            "VALID accuracy    : "
            f"{evaluation.validation_report.accuracy * 100:.2f}% "
            f"({validation_comparison.accuracy_delta * 100:+.2f})"
        )

        print(f"VALID regressions : {len(validation_comparison.regressions)}")

        print(f"Critical errors   : {evaluation.validation_report.critical_errors}")
        if validation_comparison.baseline_suggestion_counts or validation_comparison.candidate_suggestion_counts:
            print(
                f"Suggestions VALID : {validation_comparison.baseline_suggestion_counts} → "
                f"{validation_comparison.candidate_suggestion_counts}"
            )
            print(f"Suggestions dégradées : {sum(map(len, validation_comparison.suggestion_regressions.values()))}")

        if validation_comparison.improvements:
            print("Validation improvements:")

            for change in validation_comparison.improvements:
                print(f"  + {change.case_id}: {change.baseline_status} → {change.candidate_status}")

        if validation_comparison.regressions:
            print("Validation regressions:")

            for change in validation_comparison.regressions:
                print(f"  - {change.case_id}: {change.baseline_status} → {change.candidate_status}")

    print()
    print("=" * 70)


def print_selection(
    selection: PromptSelectionResult,
) -> None:
    """Affiche le classement et la recommandation de l’optimiseur.

    Args:
        selection: Recommandation et classement des candidats associé à « selection ».
    """
    print()
    print("=" * 70)
    print("PROMPT SELECTION")
    print("=" * 70)

    for candidate in selection.ranking:
        print()
        print(f"#{candidate.rank} {candidate.name}")

        print(f"Eligible          : {'YES' if candidate.eligible else 'NO'}")

        print(
            "VALID accuracy    : "
            f"{candidate.validation_accuracy * 100:.2f}% "
            f"({candidate.validation_accuracy_delta * 100:+.2f})"
        )

        print(f"VALID score       : {candidate.validation_score:.2f}/100 ({candidate.validation_score_delta:+.2f})")

        print(
            "VALID critical    : "
            f"{candidate.validation_critical_errors} "
            f"({candidate.validation_critical_errors_delta:+d})"
        )

        print(f"VALID improvements: {candidate.validation_improvements}")

        print(f"VALID regressions : {candidate.validation_regressions}")

        print(f"TRAIN score       : {candidate.train_score:.2f}/100 ({candidate.train_score_delta:+.2f})")

        if candidate.reasons:
            print("Reasons           :")

            for reason in candidate.reasons:
                print(f"  - {reason}")

    print()
    print("-" * 70)

    if selection.keep_production:
        print("RECOMMENDATION : KEEP PRODUCTION PROMPT")

    else:
        assert selection.recommended_candidate is not None

        print(f"RECOMMENDATION : {selection.recommended_candidate.name}")

        print(f"Prompt file     : {selection.recommended_candidate.prompt_path}")

    print()
    print(selection.summary)

    print()
    print("Aucune modification du prompt de production n'a été effectuée.")

    print("=" * 70)


async def main() -> None:
    """Lance une campagne de génération, d’évaluation et de sélection de prompts.

    Raises:
        SystemExit: --candidates doit être supérieur ou égal à 1.
    """
    args = parse_args()

    evaluation_model = args.evaluation_model if args.evaluation_model is not None else settings.LLM_MODEL
    evaluation_vlm_model = args.evaluation_vlm_model or settings.VLM_MODEL

    optimizer_model = args.optimizer_model if args.optimizer_model is not None else settings.VLM_MODEL

    if args.candidates < 1:
        raise SystemExit("--candidates doit être supérieur ou égal à 1.")

    if args.concurrency < 1:
        raise SystemExit("--concurrency doit être supérieur ou égal à 1.")

    services = build_default_audit_services(
        ollama_host=settings.OLLAMA_HOST,
        llm_model=evaluation_model,
        vlm_model=evaluation_vlm_model,
    )

    registry = build_default_eval_registry(services)

    task = registry.get(args.task)

    train_cases = load_eval_cases(EVALS_ROOT / "datasets" / task.name / "train.json")

    validation_cases = load_eval_cases(EVALS_ROOT / "datasets" / task.name / "validation.json")

    optimizer_llm = OllamaLLM(
        model=optimizer_model,
        host=settings.OLLAMA_HOST,
    )

    print(f"Modèle textuel configuré  : {evaluation_model}")
    print(f"Modèle visuel configuré   : {evaluation_vlm_model}")

    print(f"Modèle utilisé pour l'optimisation : {optimizer_model}")

    optimizer = PromptOptimizer(
        runner=EvalRunner(max_concurrency=args.concurrency),
        comparator=PromptComparator(),
        context_builder=OptimizationContextBuilder(
            max_problem_cases=12,
            max_anchor_cases=3,
        ),
        generator=PromptCandidateGenerator(llm=optimizer_llm),
        store=PromptCandidateStore(root_directory=(EVALS_ROOT / "prompts")),
    )

    result = await optimizer.optimize(
        task=task,
        train_cases=train_cases,
        validation_cases=validation_cases,
        candidate_count=args.candidates,
    )

    print_result(result)

    selector = PromptSelector()

    selection = selector.select(result)

    print_selection(selection)


if __name__ == "__main__":
    asyncio.run(main())
