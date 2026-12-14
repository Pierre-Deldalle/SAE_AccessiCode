from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from accessi_code.config import settings
from accessi_code.service.default_services import (
    build_default_audit_services,
)
from evals.comparison.comparator import (
    PromptComparator,
)
from evals.datasets.loader import load_eval_cases
from evals.models.comparison import (
    PromptComparison,
)
from evals.models.report import EvalReport
from evals.prompts.loader import (
    load_prompt_variants,
)
from evals.runners.runner import EvalRunner
from evals.tasks.default_registry import (
    build_default_eval_registry,
)

EVALS_ROOT = Path(__file__).resolve().parent


def parse_args() -> argparse.Namespace:
    """Déclare les options de la commande et lit les arguments fournis.

    Returns:
        Arguments lus pour la commande.
    """
    parser = argparse.ArgumentParser(
        description=("Compare plusieurs variantes d'un prompt AccessiCode."),
    )

    parser.add_argument(
        "task",
        help="Tâche IA à comparer, par exemple title.",
    )

    parser.add_argument(
        "--dataset",
        default="train",
        help="Dataset utilisé pour la comparaison.",
    )

    parser.add_argument(
        "--concurrency",
        type=int,
        default=2,
        help=("Nombre maximal d'appels IA exécutés simultanément."),
    )
    parser.add_argument("--llm-model", help="Modèle textuel Ollama (par défaut : LLM_MODEL).")
    parser.add_argument("--vlm-model", help="Modèle visuel Ollama (par défaut : VLM_MODEL).")
    parser.add_argument("--prompts-dir", type=Path, help="Dossier contenant les candidats .txt à comparer.")

    return parser.parse_args()


def print_comparison(
    comparison: PromptComparison,
) -> None:
    """Affiche les écarts entre le prompt de référence et le candidat, par score et par cas.

    Args:
        comparison: Comparaison détaillée associé à « comparison ».
    """
    print()
    print("=" * 70)

    print(f"{comparison.baseline_name} VS {comparison.candidate_name}")

    print("=" * 70)

    print(
        "Accuracy : "
        f"{comparison.baseline_accuracy * 100:.2f}% "
        "→ "
        f"{comparison.candidate_accuracy * 100:.2f}% "
        f"({comparison.accuracy_delta * 100:+.2f})"
    )

    print(
        "Decision score : "
        f"{comparison.baseline_score:.2f} "
        "→ "
        f"{comparison.candidate_score:.2f} "
        f"({comparison.score_delta:+.2f})"
    )

    print(f"Critical errors : {comparison.baseline_critical_errors} → {comparison.candidate_critical_errors}")
    if comparison.baseline_suggestion_counts or comparison.candidate_suggestion_counts:
        print(f"Suggestions : {comparison.baseline_suggestion_counts} → {comparison.candidate_suggestion_counts}")
        for label, changes in (
            ("Suggestions améliorées", comparison.suggestion_improvements),
            ("Suggestions dégradées", comparison.suggestion_regressions),
        ):
            print(f"{label} : {sum(map(len, changes.values()))}")
            for case_id, indices in changes.items():
                print(f"  - {case_id}: éléments {', '.join(str(index + 1) for index in indices)}")

    print()

    print(f"Improvements : {len(comparison.improvements)}")

    for change in comparison.improvements:
        print(f"  + {change.case_id}: {change.baseline_status} → {change.candidate_status} ({change.score_delta:+.0f})")

    print()

    print(f"Regressions : {len(comparison.regressions)}")

    for change in comparison.regressions:
        print(f"  - {change.case_id}: {change.baseline_status} → {change.candidate_status} ({change.score_delta:+.0f})")

    print()

    print(f"Confidence / score improvements : {len(comparison.score_improvements)}")

    for change in comparison.score_improvements:
        print(f"  ↑ {change.case_id}: {change.baseline_score:.0f} → {change.candidate_score:.0f}")

    print()

    print(f"Confidence / score regressions : {len(comparison.score_regressions)}")

    for change in comparison.score_regressions:
        print(f"  ↓ {change.case_id}: {change.baseline_score:.0f} → {change.candidate_score:.0f}")


async def main() -> None:
    """Charge les variantes et compare leurs résultats sur le jeu demandé.

    Raises:
        SystemExit: --concurrency doit être supérieur ou égal à 1.
    """
    args = parse_args()

    if args.concurrency < 1:
        raise SystemExit("--concurrency doit être supérieur ou égal à 1.")

    services = build_default_audit_services(
        ollama_host=settings.OLLAMA_HOST,
        llm_model=args.llm_model or settings.LLM_MODEL,
        vlm_model=args.vlm_model or settings.VLM_MODEL,
    )

    registry = build_default_eval_registry(
        services,
    )

    task = registry.get(args.task)

    dataset_path = EVALS_ROOT / "datasets" / task.name / f"{args.dataset}.json"

    cases = load_eval_cases(dataset_path)

    prompts_directory = args.prompts_dir or EVALS_ROOT / "prompts" / task.name

    candidates = load_prompt_variants(prompts_directory)

    for candidate in candidates:
        task.validate_prompt_template(candidate.template)

    runner = EvalRunner(max_concurrency=args.concurrency)

    print(f"Exécution du prompt de référence (concurrency={args.concurrency})...")

    baseline_results = await runner.run(
        task=task,
        cases=cases,
    )

    baseline_report = EvalReport.from_results(
        task_name=task.name,
        dataset_name=args.dataset,
        results=baseline_results,
    )

    comparator = PromptComparator()

    for candidate in candidates:
        print()
        print(f"Exécution de {candidate.name}...")

        candidate_results = await runner.run(
            task=task,
            cases=cases,
            prompt_template=candidate.template,
        )

        candidate_report = EvalReport.from_results(
            task_name=task.name,
            dataset_name=args.dataset,
            results=candidate_results,
        )

        comparison = comparator.compare(
            baseline_name="production",
            baseline_results=baseline_results,
            baseline_report=baseline_report,
            candidate_name=candidate.name,
            candidate_results=candidate_results,
            candidate_report=candidate_report,
        )

        print_comparison(comparison)


if __name__ == "__main__":
    asyncio.run(main())
