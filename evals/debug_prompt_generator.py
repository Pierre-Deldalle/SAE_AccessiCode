from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from accessi_code.ai.clients.llm import OllamaLLM
from accessi_code.config import settings
from accessi_code.service.default_services import build_default_audit_services
from evals.optimization.generator import (
    PromptCandidateGenerator,
    PromptGenerationError,
)
from evals.tasks.default_registry import build_default_eval_registry


def parse_args() -> argparse.Namespace:
    """Déclare les options de la commande et lit les arguments fournis.

    Returns:
        Arguments lus pour la commande.
    """
    parser = argparse.ArgumentParser(
        description=("Teste uniquement la génération de prompts à partir d'un contexte d'optimisation déjà calculé.")
    )

    parser.add_argument(
        "context",
        type=Path,
        help=("Chemin vers optimization_context.json."),
    )

    parser.add_argument(
        "--candidates",
        type=int,
        default=1,
        help=("Nombre de prompts candidats à générer."),
    )

    return parser.parse_args()


async def main() -> None:
    """Génère des candidats à titre de diagnostic à partir du contexte d’optimisation.

    Raises:
        SystemExit: --candidates doit être supérieur ou égal à 1.
    """
    args = parse_args()

    if args.candidates < 1:
        raise SystemExit("--candidates doit être supérieur ou égal à 1.")

    context_path = args.context.resolve()

    if not context_path.exists():
        raise SystemExit(f"Fichier introuvable : {context_path}")

    optimization_context = json.loads(context_path.read_text(encoding="utf-8"))
    task_name = optimization_context.get("task") if isinstance(optimization_context, dict) else None
    if not isinstance(task_name, str) or not task_name:
        raise SystemExit("Le contexte d'optimisation doit indiquer le nom de la tâche dans le champ 'task'.")

    services = build_default_audit_services(
        ollama_host=settings.OLLAMA_HOST,
        llm_model=settings.LLM_MODEL,
        vlm_model=settings.VLM_MODEL,
    )
    registry = build_default_eval_registry(services)
    try:
        task = registry.get(task_name)
    except KeyError as error:
        raise SystemExit(str(error)) from error

    optimizer_llm = OllamaLLM(
        model=settings.VLM_MODEL,
        host=settings.OLLAMA_HOST,
    )

    generator = PromptCandidateGenerator(llm=optimizer_llm)

    print("Génération du prompt candidat...")

    try:
        candidates = await generator.generate(
            spec=task.get_optimization_spec(),
            optimization_context=(optimization_context),
            candidate_count=(args.candidates),
        )

    except PromptGenerationError as error:
        failure_directory = context_path.parent / "generator_debug"

        failure_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        (failure_directory / "raw_response.txt").write_text(
            error.raw_response,
            encoding="utf-8",
        )

        if error.parsed_data is not None:
            (failure_directory / "parsed_response.json").write_text(
                json.dumps(
                    error.parsed_data,
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

        print()
        print("ÉCHEC DE LA GÉNÉRATION")

        print(str(error))

        print()
        print(f"Réponse sauvegardée dans : {failure_directory}")

        return

    print()
    print(f"{len(candidates)} candidat(s) généré(s).")

    for candidate in candidates:
        output_path = context_path.parent / (f"debug_{candidate.name}.txt")

        output_path.write_text(
            candidate.template,
            encoding="utf-8",
        )

        print()
        print(f"{candidate.name} :")

        print(candidate.template)

        print()
        print(f"Sauvegardé dans : {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
