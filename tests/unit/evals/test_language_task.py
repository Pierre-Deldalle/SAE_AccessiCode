import json
from unittest.mock import AsyncMock

import pytest

from accessi_code.ai.analyzers.page_analyzer import OllamaPageAnalyzer
from accessi_code.ai.prompts.page import LANGUAGE_PROMPT
from evals.models.case import EvalCase
from evals.models.result import EvalStatus
from evals.runners.runner import EvalRunner
from evals.tasks.language import LanguageEvalTask


@pytest.mark.asyncio
async def test_language_task_uses_the_production_prompt_and_grades_the_verdict():
    """Verify that language task uses the production prompt and grades the verdict."""
    case = EvalCase(
        id="example",
        input_data={"lang": "fr-CA", "content": "Le guichet ouvre à neuf heures."},
        expected={"relevant": True},
    )
    response = {
        "relevant": True,
        "detected_language": "fr",
        "explanation": "Le texte est en français.",
        "uncertainties": [],
        "confidence": "high",
    }
    llm = AsyncMock()
    llm.generate.return_value = json.dumps(response)
    task = LanguageEvalTask(OllamaPageAnalyzer(llm))

    task.validate_prompt_template(task.get_production_prompt_template())
    result = await EvalRunner().run_one(task, case)

    llm.generate.assert_awaited_once_with(
        LANGUAGE_PROMPT.format(**case.input_data), format="json", max_tokens=600, temperature=0
    )
    assert result.status is EvalStatus.CORRECT
    assert result.decision_score == 100
    assert result.actual == {**response, "suggestion": None}


@pytest.mark.asyncio
async def test_language_task_forwards_a_candidate_without_modifying_the_production_prompt():
    """Verify that language task forwards a candidate without modifying the production prompt."""
    case = EvalCase("ambiguous", {"lang": "en", "content": "4:30 · 24 €", "extra": "exclu"}, {"relevant": None})
    candidate = 'Langue {lang}\nContenu {content}\n{{"relevant": null}}'
    llm = AsyncMock()
    llm.generate.return_value = '{"relevant": null, "explanation": "Aucun indice linguistique.", "confidence": "high"}'
    task = LanguageEvalTask(OllamaPageAnalyzer(llm))

    task.validate_prompt_template(candidate)
    result = await EvalRunner().run_one(task, case, prompt_template=candidate)

    assert llm.generate.await_args.args[0] == 'Langue en\nContenu 4:30 · 24 €\n{"relevant": null}'
    assert task.get_production_prompt_template() == LANGUAGE_PROMPT
    assert task.format_case_for_optimization(case) == {"lang": "en", "content": "4:30 · 24 €"}
    assert result.status is EvalStatus.CORRECT


@pytest.mark.asyncio
@pytest.mark.parametrize("inputs", [{"content": "Menu"}, {"lang": "fr", "content": 123}])
async def test_language_task_rejects_invalid_inputs_before_calling_the_model(inputs):
    """Verify that language task rejects invalid inputs before calling the model.

    Args:
        inputs: Scenario value for inputs.
    """
    llm = AsyncMock()
    task = LanguageEvalTask(OllamaPageAnalyzer(llm))
    case = EvalCase("invalid", inputs, {"relevant": None})

    result = await EvalRunner().run_one(task, case)

    assert result.status is EvalStatus.ERROR
    assert result.error_type == "ValueError"
    llm.generate.assert_not_awaited()
