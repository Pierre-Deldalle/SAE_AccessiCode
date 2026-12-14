import json
from collections import Counter
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from accessi_code.ai.prompts import images, page, relevance, sensory, structure
from accessi_code.service.default_services import build_default_audit_services
from evals.comparison.comparator import PromptComparator
from evals.datasets.loader import load_eval_cases
from evals.graders.suggestion import grade_suggestions
from evals.models.case import EvalCase
from evals.models.result import EvalStatus
from evals.optimization.context import OptimizationContextBuilder
from evals.optimization.generator import PromptCandidateGenerator
from evals.optimization.optimizer import PromptOptimizer
from evals.optimization.storage import PromptCandidateStore
from evals.runners.runner import EvalRunner
from evals.selection.selector import PromptSelector
from evals.tasks.default_registry import build_default_eval_registry

DATASETS = Path(__file__).resolve().parents[3] / "evals" / "datasets"
SPLITS = ("train", "validation", "test")
MIN_CASES = {"train": 50, "validation": 25, "test": 25}
PROMPTS = {
    "title": page.TITLE_PROMPT,
    "language": page.LANGUAGE_PROMPT,
    "text_relevance": relevance.RELEVANCE_BATCH_PROMPT,
    "structure_candidates": structure.STRUCTURE_BATCH_PROMPT,
    "heading_hierarchy": structure.HEADING_HIERARCHY_PROMPT,
    "sensory_text": sensory.SENSORY_BATCH_PROMPT,
    "sensory_image": sensory.SENSORY_IMAGE_PROMPT,
    "image_observation": images.IMAGE_INFORMATION_PROMPT,
    "image_information_role": images.IMAGE_INFORMATION_ROLE_PROMPT,
    "image_element_role": images.IMAGE_ELEMENT_ROLE_PROMPT,
    "image_map_area_role": images.IMAGE_MAP_AREA_ROLE_PROMPT,
    "image_detailed_description": images.DETAILED_DESCRIPTION_PROMPT,
    "image_profile": images.IMAGE_PROFILE_PROMPT,
    "image_alternative": images.ALTERNATIVE_RELEVANCE_PROMPT,
}
SUGGESTION_TASKS = {
    "title",
    "language",
    "text_relevance",
    "structure_candidates",
    "sensory_text",
    "sensory_image",
    "image_alternative",
    "image_detailed_description",
}


def build_registry_with_model(response: dict):
    """Prepare the registry with model used by the scenario.

    Args:
        response: Scenario value for response.

    Returns:
        The result or test double prepared for the scenario.
    """
    services = build_default_audit_services(ollama_host="http://unused", llm_model="test", vlm_model="test-vision")
    llm = services.page_analyzer.llm
    vlm = services.image_analyzer.vlm
    llm.generate = AsyncMock(return_value=json.dumps(response))
    vlm.generate = AsyncMock(return_value=json.dumps(response))
    return build_default_eval_registry(services), llm.generate, vlm.generate


def model_response(task_name: str, expected: dict) -> dict:
    """Provide the model response fixture or helper used by this scenario.

    Args:
        task_name: Scenario value for task name.
        expected: Expected output or verdict for this scenario.

    Returns:
        The result or test double prepared for the scenario.
    """
    if task_name == "image_observation":
        return {"summary": " ; ".join(fact[0] for fact in expected["facts"]), "important_information": []}

    feedback = {"confidence": "high", "explanation": "Les indices du cas étayent cette réponse."}
    if "items" in expected:
        # Le modèle peut fournir les résultats dans un ordre différent.
        entries = [{"id": index, **model_response(task_name, item)} for index, item in enumerate(expected["items"])]
        return {"results": entries[::-1]}
    response = {**expected, **feedback}
    if suggestion := expected.get("suggestion"):
        response["suggestion"] = suggestion.get("code") or ". ".join(fact[0] for fact in suggestion["facts"])
    return response


@pytest.mark.parametrize("task_name", PROMPTS)
@pytest.mark.asyncio
async def test_real_analyzer_routes_and_datasets(task_name):
    """Verify the real analyzer routes and datasets scenario.

    Args:
        task_name: Scenario value for task name.
    """
    ids, inputs = set(), set()
    scene_splits = {}
    runner = EvalRunner()
    for split in SPLITS:
        cases = load_eval_cases(DATASETS / task_name / f"{split}.json")
        assert len(cases) >= MIN_CASES[split]
        if task_name in SUGGESTION_TASKS:
            expectations = [
                item["suggestion"]
                for case in cases
                for item in case.expected.get("items", [case.expected])
                if "suggestion" in item
            ]
            assert any(expectations) and None in expectations, (task_name, split)
        for case in cases:
            serialized = json.dumps(case.input_data, sort_keys=True)
            assert case.id not in ids and serialized not in inputs
            ids.add(case.id)
            inputs.add(serialized)
            if scene := case.metadata.get("scene"):
                assert scene_splits.setdefault(scene, split) == split, (task_name, scene)
            registry, llm, vlm = build_registry_with_model(model_response(task_name, case.expected))
            assert set(registry.names()) == set(PROMPTS)
            task = registry.get(task_name)
            assert task.get_production_prompt_template() == PROMPTS[task_name]
            assert task.format_case_for_optimization(case)
            template = task.get_production_prompt_template()
            candidate = "MARQUEUR DE TEST\n" + template
            task.validate_prompt_template(template)
            task.validate_prompt_template(candidate)

            model, other = (vlm, llm) if task_name == "image_observation" else (llm, vlm)
            baseline = await runner.run_one(task, case)
            assert baseline.status is EvalStatus.CORRECT, (case.id, baseline)
            items = case.expected.get("items", [case.expected])
            assert baseline.suggestion_grades == {
                index: "correct" if item["suggestion"] else "abstained"
                for index, item in enumerate(items)
                if "suggestion" in item
            }, case.id
            assert not model.await_args.args[0].startswith("MARQUEUR DE TEST")
            model.reset_mock()
            result = await runner.run_one(task, case, prompt_template=candidate)
            assert result.status is EvalStatus.CORRECT, (case.id, result)
            assert result.suggestion_grades == baseline.suggestion_grades
            assert model.await_count == 1
            assert model.await_args.args[0].startswith("MARQUEUR DE TEST")
            other.assert_not_awaited()
            if task_name == "image_observation":
                assert Path(model.await_args.kwargs["image"]).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize("split", SPLITS)
def test_shared_templates_cover_every_mode_in_each_split(split):
    """Verify the shared templates cover every mode in each split scenario.

    Args:
        split: Scenario value for split.
    """
    for task, key, kinds in [
        ("text_relevance", "kind", relevance.RELEVANCE_KINDS),
        ("structure_candidates", "kind", structure.STRUCTURE_RULES),
        ("sensory_text", "kind", sensory.SENSORY_RULES),
        ("sensory_image", "kind", sensory.SENSORY_RULES),
        ("image_alternative", "mode", images.ALTERNATIVE_RULES),
    ]:
        cases = load_eval_cases(DATASETS / task / f"{split}.json")
        assert {case.input_data[key] for case in cases} == kinds.keys()
        if task == "text_relevance":
            assert min(Counter(case.input_data[key] for case in cases).values()) >= 2
        if task == "structure_candidates":
            assert sum(case.input_data[key] == "presentation_quote" for case in cases) >= 2


@pytest.mark.asyncio
async def test_visual_observation_rejects_correct_values_assigned_to_wrong_labels():
    """Verify that visual observation rejects correct values assigned to wrong labels."""
    cases = load_eval_cases(DATASETS / "image_observation" / "train.json")
    case = next(case for case in cases if case.input_data["image"] == "visuel_visites.png")
    registry, _, _ = build_registry_with_model(
        {"summary": "Lundi 42 visites ; jeudi 71 visites ; samedi 18 visites.", "important_information": []}
    )
    result = await EvalRunner().run_one(registry.get("image_observation"), case)
    assert result.status is EvalStatus.INCORRECT
    assert result.is_critical
    assert "contradicted_visual_facts" in result.decision_issues


@pytest.mark.asyncio
async def test_missing_batch_element_is_not_scored_as_a_correct_abstention():
    """Verify that missing batch element is not scored as a correct abstention."""
    registry, _, _ = build_registry_with_model({"results": []})
    case = EvalCase(
        "unclear",
        {"kind": "frame_title", "items": [{"text": "Présentation"}]},
        {"items": [{"relevant": None}]},
    )
    result = await EvalRunner().run_one(registry.get("text_relevance"), case)
    assert result.status is EvalStatus.INCORRECT
    assert result.decision_score == 0
    assert "missing_or_invalid_batch_item" in result.decision_issues


@pytest.mark.parametrize(
    ("suggestion", "grade"),
    [
        ("Utiliser le code en.", "correct"),
        ('Déclarer lang="en" sur html.', "correct"),
        ("Ce document est rédigé en anglais.", "incorrect"),
        ("Utiliser fr comme code de langue.", "incorrect"),
        (None, "missing"),
    ],
)
def test_suggestion_requires_a_correct_language_code(suggestion, grade):
    """Verify that suggestion requires a correct language code.

    Args:
        suggestion: Correction supplied by the simulated model.
        grade: Scenario value for grade.
    """
    assert grade_suggestions({"suggestion": {"code": "en"}}, {"suggestion": suggestion}) == {0: grade}


def test_suggestion_grades_batched_facts_abstention_and_missing_element():
    """Verify the suggestion grades batched facts abstention and missing element scenario."""
    expected = {
        "items": [
            {"suggestion": {"facts": [["voie sud", "accès sud"]], "forbidden": ["fermée"]}},
            {"suggestion": None},
            {"suggestion": None},
            {"suggestion": None},
            {},
        ]
    }
    actual = {
        "items": [
            {"suggestion": "Accès sud ouvert."},
            {"suggestion": None},
            {"suggestion": "Inventée."},
            {"explanation": "L'élément est absent de la réponse IA."},
            {"suggestion": "Hors annotation."},
        ]
    }
    assert grade_suggestions(expected, actual) == {0: "correct", 1: "abstained", 2: "unexpected", 3: "unavailable"}
    actual["items"][0]["suggestion"] = "La voie sud est fermée."
    assert grade_suggestions(expected, actual)[0] == "incorrect"


@pytest.mark.asyncio
async def test_optimizer_rejects_losing_an_annotated_suggestion_even_with_better_verdicts(tmp_path):
    """Verify that optimizer rejects losing an annotated suggestion even with better verdicts.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    validation = load_eval_cases(DATASETS / "language" / "validation.json")
    repair = next(case for case in validation if case.expected.get("suggestion"))
    conforming = next(case for case in validation if case.expected["relevant"] is True)
    train = load_eval_cases(DATASETS / "language" / "train.json")[0]
    registry, llm, _ = build_registry_with_model({})
    good_repair = model_response("language", repair.expected)
    good_conforming = model_response("language", conforming.expected)
    train_response = model_response("language", train.expected)
    llm.side_effect = [
        json.dumps(response)
        for response in (
            train_response,
            good_repair,
            {**good_conforming, "relevant": None},
            train_response,
            {**good_repair, "suggestion": None},
            good_conforming,
        )
    ]
    generator_model = AsyncMock()
    generator_model.generate.return_value = json.dumps({"prompt": "Variante complète.\n" + page.LANGUAGE_PROMPT})
    optimizer = PromptOptimizer(
        runner=EvalRunner(),
        comparator=PromptComparator(),
        context_builder=OptimizationContextBuilder(),
        generator=PromptCandidateGenerator(generator_model),
        store=PromptCandidateStore(tmp_path),
    )
    outcome = await optimizer.optimize(
        task=registry.get("language"), train_cases=[train], validation_cases=[repair, conforming], candidate_count=1
    )
    comparison = outcome.candidates[0].validation_comparison
    assert comparison.accuracy_delta == 0.5
    assert comparison.suggestion_regressions == {repair.id: [0]}
    assert outcome.candidates[0].validation_report.suggestion_counts == {"missing": 1, "abstained": 1}
    saved = json.loads((outcome.output_directory / "evaluation.json").read_text(encoding="utf-8"))
    assert saved[0]["validation"]["comparison"]["suggestion_regressions"] == {repair.id: [0]}
    assert PromptSelector().select(outcome).keep_production


@pytest.mark.parametrize("task_name", ["text_relevance", "image_observation"])
@pytest.mark.asyncio
async def test_optimizer_compares_and_saves_real_tasks_with_simulated_ollama(task_name, tmp_path):
    """Verify the optimizer compares and saves real tasks with simulated ollama scenario.

    Args:
        task_name: Scenario value for task name.
        tmp_path: Per-test temporary directory for input and output files.
    """
    train = load_eval_cases(DATASETS / task_name / "train.json")[0]
    validation = load_eval_cases(DATASETS / task_name / "validation.json")[0]
    registry, llm, vlm = build_registry_with_model({})
    task = registry.get(task_name)
    model = vlm if task_name == "image_observation" else llm
    valid_response = model_response(task_name, validation.expected)
    if task_name == "image_observation":
        initial_response = {"summary": "Image", "important_information": []}
    else:
        initial_response = {"results": []}
    train_response = model_response(task_name, train.expected)
    model.side_effect = [
        json.dumps(response) for response in (train_response, initial_response, train_response, valid_response)
    ]
    generator_model = AsyncMock()
    generator_model.generate.return_value = json.dumps({"prompt": "Variante complète.\n" + PROMPTS[task_name]})
    optimizer = PromptOptimizer(
        runner=EvalRunner(),
        comparator=PromptComparator(),
        context_builder=OptimizationContextBuilder(),
        generator=PromptCandidateGenerator(generator_model),
        store=PromptCandidateStore(tmp_path),
    )

    outcome = await optimizer.optimize(task=task, train_cases=[train], validation_cases=[validation], candidate_count=1)

    assert model.await_count == 4
    assert outcome.baseline_validation_report.accuracy == 0
    assert (outcome.output_directory / "evaluation.json").is_file()
    selected = PromptSelector().select(outcome).recommended_candidate
    assert selected is not None and selected.name == "candidate_001"
    assert selected.validation_accuracy == 1
