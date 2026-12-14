from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from accessi_code.config import settings
from accessi_code.service.default_services import (
    build_default_audit_services,
)
from evals.datasets.loader import load_eval_cases
from evals.models.report import EvalReport
from evals.models.result import EvalResult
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
        description="Exécute les évaluations IA d'AccessiCode.",
    )

    parser.add_argument(
        "task",
        help="Fonctionnalité IA à évaluer, par exemple : title.",
    )

    parser.add_argument(
        "--dataset",
        default="train",
        help="Dataset à utiliser : train, validation ou test.",
    )

    parser.add_argument(
        "--concurrency",
        type=int,
        default=2,
        help=("Nombre maximal d'appels IA exécutés simultanément."),
    )

    parser.add_argument(
        "--prompt-file",
        type=Path,
        default=None,
        help=("Prompt candidat à utiliser à la place du prompt de production."),
    )

    parser.add_argument(
        "--llm-model",
        type=str,
        default=None,
        help=("Modèle textuel Ollama à utiliser pour l'évaluation. Par défaut, utilise settings.LLM_MODEL."),
    )
    parser.add_argument("--vlm-model", help="Modèle visuel Ollama à utiliser (par défaut : VLM_MODEL).")

    return parser.parse_args()


def load_prompt_template(
    *,
    task,
    prompt_file: Path | None,
) -> str | None:
    """Charge et valide le gabarit candidat, ou laisse l’analyse utiliser le prompt de production.

    Args:
        task: Tâche d’évaluation qui définit l’exécution et la notation des cas.
        prompt_file: Chemin du fichier candidat, ou None pour conserver le prompt de production.

    Returns:
        Texte, ou None si elle n’est pas disponible.
    """
    if prompt_file is None:
        return None

    prompt_path = prompt_file.resolve()

    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt introuvable : {prompt_path}")

    prompt_template = prompt_path.read_text(encoding="utf-8")

    task.validate_prompt_template(prompt_template)

    return prompt_template


def get_dataset_path(
    task_name: str,
    dataset_name: str,
) -> Path:
    """Construit le chemin local du jeu d’évaluation demandé.

    Args:
        task_name: Nom de la tâche dans le registre d’évaluation.
        dataset_name: Nom du jeu utilisé pour la campagne.

    Returns:
        Chemin local disponible pour la suite du traitement.
    """
    return EVALS_ROOT / "datasets" / task_name / f"{dataset_name}.json"


def print_result(
    result: EvalResult,
) -> None:
    """Affiche le verdict, la note et les diagnostics d’un cas.

    Args:
        result: Résultat de l’exécution à présenter ou à exploiter.
    """
    print("-" * 60)

    print(f"Case             : {result.case_id}")

    print(f"Status           : {result.status.value.upper()}")

    print(f"Decision score   : {result.decision_score:.2f} / 100")

    print(
        "Expected         :",
        json.dumps(
            result.expected,
            ensure_ascii=False,
        ),
    )

    if result.actual is not None:
        print(
            "Actual           :",
            json.dumps(
                result.actual,
                ensure_ascii=False,
            ),
        )

    if result.confidence is not None:
        print(f"Confidence       : {result.confidence}")

    if result.decision_issues:
        print(
            "Decision issues  :",
            ", ".join(result.decision_issues),
        )

    if result.integrity_score is not None:
        print(f"Integrity score  : {result.integrity_score:.2f} / 100")

    if result.integrity_issues:
        print(
            "Integrity issues :",
            ", ".join(result.integrity_issues),
        )

    if result.suggestion_grades:
        print(f"Suggestions      : {result.suggestion_grades}")

    if result.error_type is not None:
        print(f"Error type       : {result.error_type}")

    if result.error_message is not None:
        print(f"Error            : {result.error_message}")


def print_summary(
    report: EvalReport,
) -> None:
    """Affiche les métriques agrégées du jeu d’évaluation.

    Args:
        report: Rapport contenant la synthèse des résultats.
    """
    print()
    print("=" * 60)
    print("ACCESSICODE AI EVALUATION")
    print("=" * 60)

    print(f"Task                    : {report.task_name}")

    print(f"Dataset                 : {report.dataset_name}")

    print(f"Cases                   : {report.total_cases}")

    print()

    print(f"Correct                 : {report.correct}")

    print(f"Incorrect               : {report.incorrect}")

    print(f"Errors                  : {report.errors}")

    print(f"Accuracy                : {report.accuracy * 100:.2f} %")

    print(f"Average decision score  : {report.average_decision_score:.2f} / 100")
    if report.suggestion_counts:
        print(f"Suggestions             : {report.suggestion_counts}")

    print()

    if report.uses_ternary_decision:
        print(
            "TRUE accuracy           : "
            f"{report.true_correct}/{report.true_total} "
            f"({report.percentage(report.true_correct, report.true_total):.2f} %)"
        )

        print(
            "FALSE accuracy          : "
            f"{report.false_correct}/{report.false_total} "
            f"({report.percentage(report.false_correct, report.false_total):.2f} %)"
        )

        print(
            "NULL accuracy           : "
            f"{report.null_correct}/{report.null_total} "
            f"({report.percentage(report.null_correct, report.null_total):.2f} %)"
        )

        print()

    print(f"Critical errors         : {report.critical_errors}")
    if report.uses_ternary_decision:
        print(f"Forced verdicts         : {report.forced_verdicts}")

        print(f"Unnecessary abstentions : {report.unnecessary_abstentions}")

        print(f"Correct but low conf.   : {report.unnecessary_low_confidence}")
    elif report.decision_issue_counts:
        print("Decision issue details :")
        for issue, count in sorted(report.decision_issue_counts.items()):
            print(f"  - {issue}: {count}")

    print()

    print(f"Avg response integrity  : {report.average_integrity_score:.2f} / 100")

    print(f"Integrity problems      : {report.integrity_problems}")

    if report.integrity_issue_counts:
        print()

        print("Integrity issue details :")

        for issue, count in sorted(report.integrity_issue_counts.items()):
            print(f"  - {issue}: {count}")

    print("=" * 60)


async def main() -> None:
    """Exécute le jeu demandé pour la tâche et affiche son rapport.

    Raises:
        SystemExit: --concurrency doit être supérieur ou égal à 1.
    """
    args = parse_args()

    evaluation_model = args.llm_model if args.llm_model is not None else settings.LLM_MODEL

    if args.concurrency < 1:
        raise SystemExit("--concurrency doit être supérieur ou égal à 1.")

    services = build_default_audit_services(
        ollama_host=settings.OLLAMA_HOST,
        llm_model=evaluation_model,
        vlm_model=args.vlm_model or settings.VLM_MODEL,
    )

    registry = build_default_eval_registry(
        services,
    )

    try:
        task = registry.get(args.task)

    except KeyError as error:
        raise SystemExit(str(error)) from error

    prompt_template: str | None = None

    try:
        prompt_template = load_prompt_template(
            task=task,
            prompt_file=(args.prompt_file),
        )

    except (
        FileNotFoundError,
        ValueError,
    ) as error:
        raise SystemExit(str(error)) from error

    dataset_path = get_dataset_path(
        task_name=task.name,
        dataset_name=args.dataset,
    )

    try:
        cases = load_eval_cases(
            dataset_path,
        )

    except (
        FileNotFoundError,
        ValueError,
    ) as error:
        raise SystemExit(str(error)) from error

    print()
    print("=" * 60)
    print("ACCESSICODE AI EVALUATION")
    print("=" * 60)

    print(f"Task       : {task.name}")

    print(f"Dataset    : {args.dataset}")

    print(f"File       : {dataset_path}")

    print(f"Cases      : {len(cases)}")

    print(f"Concurrency: {args.concurrency}")

    print(f"Modèle textuel évalué : {evaluation_model}")
    print(f"Modèle visuel configuré : {args.vlm_model or settings.VLM_MODEL}")

    print("=" * 60)
    print()

    runner = EvalRunner(max_concurrency=args.concurrency)

    results = await runner.run(
        task=task,
        cases=cases,
        prompt_template=prompt_template,
    )

    for result in results:
        print_result(result)

    report = EvalReport.from_results(
        task_name=task.name,
        dataset_name=args.dataset,
        results=results,
    )

    print_summary(report)


if __name__ == "__main__":
    asyncio.run(main())
