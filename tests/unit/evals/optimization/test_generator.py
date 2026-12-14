import json

import pytest

from evals.optimization.generator import (
    PromptCandidateGenerator,
    PromptGenerationError,
)
from evals.prompts.templates import normalize_prompt_template, validate_prompt_template
from evals.tasks.spec import PromptOptimizationSpec
from evals.tasks.title import TITLE_OPTIMIZATION_SPEC


class FakeLLM:
    """Model the LLM dependency used by these scenarios."""

    def __init__(
        self,
        responses: str | list[str],
    ):
        """Initialize the fake LLM test double with the supplied state.

        Args:
            responses: Scenario value for responses.
        """
        if isinstance(responses, str):
            self.responses = [responses]
        else:
            self.responses = list(responses)

        self.calls = 0
        self.prompts: list[str] = []
        self.kwargs: list[dict] = []

    async def generate(
        self,
        prompt: str,
        **kwargs,
    ) -> str:
        """Simulate model generation for the scenario.

        Args:
            prompt: Scenario value for prompt.
            **kwargs: Scenario value for kwargs.

        Returns:
            The result or test double prepared for the scenario.
        """
        if self.calls >= len(self.responses):
            raise AssertionError("FakeLLM : aucun résultat prévu pour cet appel.")

        self.prompts.append(prompt)

        self.kwargs.append(kwargs)

        response = self.responses[self.calls]

        self.calls += 1

        return response


@pytest.mark.asyncio
async def test_generator_creates_candidates():
    """Verify that generator creates candidates."""
    llm = FakeLLM(
        [
            json.dumps({"prompt": ("Prompt candidat 1 {title} {heading} {content}")}),
            json.dumps({"prompt": ("Prompt candidat 2 {title} {heading} {content}")}),
        ]
    )

    generator = PromptCandidateGenerator(llm=llm)

    candidates = await generator.generate(
        spec=TITLE_OPTIMIZATION_SPEC,
        optimization_context={
            "task": "title",
            "problematic_cases": [],
        },
        candidate_count=2,
    )

    assert len(candidates) == 2

    assert candidates[0].name == "candidate_001"

    assert candidates[1].name == "candidate_002"

    assert candidates[0].template == ("Prompt candidat 1 {title} {heading} {content}")

    assert candidates[1].template == ("Prompt candidat 2 {title} {heading} {content}")

    assert candidates[0].rationale == ""

    assert candidates[1].rationale == ""

    assert llm.calls == 2


@pytest.mark.asyncio
async def test_generator_removes_duplicate_prompts():
    """Verify that generator removes duplicate prompts."""
    llm = FakeLLM(
        [
            json.dumps({"prompt": "Même prompt"}),
            json.dumps({"prompt": "Même prompt"}),
            json.dumps({"prompt": "Autre prompt"}),
        ]
    )

    generator = PromptCandidateGenerator(llm=llm)

    candidates = await generator.generate(
        spec=TITLE_OPTIMIZATION_SPEC,
        optimization_context={},
        candidate_count=2,
    )

    assert len(candidates) == 2

    assert candidates[0].template == "Même prompt"

    assert candidates[1].template == "Autre prompt"

    #
    # 1 appel pour candidate_001
    # +
    # 2 appels pour candidate_002,
    # car sa première tentative est un doublon.
    #
    assert llm.calls == 3


@pytest.mark.asyncio
async def test_generator_respects_candidate_count():
    """Verify the generator respects candidate count scenario."""
    llm = FakeLLM(
        [
            json.dumps({"prompt": "Prompt A"}),
            json.dumps({"prompt": "Prompt B"}),
            json.dumps({"prompt": "Prompt C"}),
        ]
    )

    generator = PromptCandidateGenerator(llm=llm)

    candidates = await generator.generate(
        spec=TITLE_OPTIMIZATION_SPEC,
        optimization_context={},
        candidate_count=2,
    )

    assert len(candidates) == 2

    assert candidates[0].template == "Prompt A"

    assert candidates[1].template == "Prompt B"

    #
    # Le troisième résultat FakeLLM
    # ne doit jamais être consommé.
    #
    assert llm.calls == 2


@pytest.mark.asyncio
async def test_generator_rejects_invalid_candidate_count():
    """Verify that generator rejects invalid candidate count."""
    generator = PromptCandidateGenerator(llm=FakeLLM("{}"))

    with pytest.raises(
        ValueError,
        match="supérieur ou égal à 1",
    ):
        await generator.generate(
            spec=TITLE_OPTIMIZATION_SPEC,
            optimization_context={},
            candidate_count=0,
        )


@pytest.mark.asyncio
async def test_generator_rejects_missing_prompt_field():
    """Verify that generator rejects missing prompt field."""
    generator = PromptCandidateGenerator(
        llm=FakeLLM(
            [
                json.dumps({"result": "incorrect"}),
                json.dumps({"result": "toujours incorrect"}),
            ]
        )
    )

    with pytest.raises(
        PromptGenerationError,
        match=("aucun champ 'prompt'"),
    ):
        await generator.generate(
            spec=TITLE_OPTIMIZATION_SPEC,
            optimization_context={},
            candidate_count=1,
        )


@pytest.mark.asyncio
async def test_generator_rejects_empty_prompt():
    """Verify that generator rejects empty prompt."""
    generator = PromptCandidateGenerator(
        llm=FakeLLM(
            [
                json.dumps({"prompt": ""}),
                json.dumps({"prompt": "   "}),
            ]
        )
    )

    with pytest.raises(
        PromptGenerationError,
        match="prompt est vide",
    ):
        await generator.generate(
            spec=TITLE_OPTIMIZATION_SPEC,
            optimization_context={},
            candidate_count=1,
        )


def test_normalize_prompt_template_escapes_literal_json_braces():
    """Verify the normalize prompt template escapes literal JSON braces scenario."""
    prompt = """
Réponds avec :
{
  "relevant": true
}

Titre :
{title}
""".strip()

    normalized = normalize_prompt_template(prompt, TITLE_OPTIMIZATION_SPEC.required_variables)

    assert "{title}" in normalized
    assert '{{\n  "relevant": true\n}}' in normalized


def test_normalize_prompt_template_preserves_already_escaped_braces():
    """Verify that normalize prompt template preserves already escaped braces."""
    prompt = """
Réponds avec :
{{
  "relevant": true
}}

Titre :
{title}
""".strip()

    normalized = normalize_prompt_template(prompt, TITLE_OPTIMIZATION_SPEC.required_variables)

    assert normalized == prompt


def test_normalize_prompt_template_fixes_overescaped_placeholders():
    """Verify the normalize prompt template fixes overescaped placeholders scenario."""
    prompt = """
Titre :
{{title}}

Heading :
{{heading}}

Contenu :
{{content}}
""".strip()

    normalized = normalize_prompt_template(prompt, TITLE_OPTIMIZATION_SPEC.required_variables)

    assert "{title}" in normalized
    assert "{heading}" in normalized
    assert "{content}" in normalized

    assert "{{title}}" not in normalized
    assert "{{heading}}" not in normalized
    assert "{{content}}" not in normalized


def test_normalized_prompt_can_be_formatted():
    """Verify the normalized prompt can be formatted scenario."""
    prompt = """
Réponds :
{
  "relevant": true
}

Titre :
{title}

Heading :
{heading}

Contenu :
{content}
""".strip()

    normalized = normalize_prompt_template(prompt, TITLE_OPTIMIZATION_SPEC.required_variables)

    formatted = normalized.format(
        title="Contact",
        heading="Nous contacter",
        content="Téléphone et e-mail.",
    )

    assert '"relevant": true' in formatted
    assert "Contact" in formatted
    assert "Nous contacter" in formatted
    assert "Téléphone et e-mail." in formatted


@pytest.mark.asyncio
async def test_generator_rejects_duplicate_after_retry():
    """Verify that generator rejects duplicate after retry."""
    generator = PromptCandidateGenerator(
        llm=FakeLLM(
            [
                json.dumps({"prompt": "Même prompt"}),
                json.dumps({"prompt": "Même prompt"}),
                json.dumps({"prompt": "Même prompt"}),
            ]
        )
    )

    with pytest.raises(
        PromptGenerationError,
        match=("Échec sur candidate_002"),
    ) as error_info:
        await generator.generate(
            spec=TITLE_OPTIMIZATION_SPEC,
            optimization_context={},
            candidate_count=2,
        )

    assert "prompt dupliqué" in str(error_info.value)


@pytest.mark.asyncio
async def test_generator_generates_one_candidate_per_call():
    """Verify the generator generates one candidate per call scenario."""
    llm = FakeLLM(
        [
            json.dumps({"prompt": ("Prompt A {title} {heading} {content}")}),
            json.dumps({"prompt": ("Prompt B {title} {heading} {content}")}),
            json.dumps({"prompt": ("Prompt C {title} {heading} {content}")}),
        ]
    )

    generator = PromptCandidateGenerator(llm=llm)

    candidates = await generator.generate(
        spec=TITLE_OPTIMIZATION_SPEC,
        optimization_context={},
        candidate_count=3,
    )

    assert len(candidates) == 3

    assert llm.calls == 3

    assert candidates[0].name == "candidate_001"

    assert candidates[1].name == "candidate_002"

    assert candidates[2].name == "candidate_003"


@pytest.mark.asyncio
async def test_generator_uses_task_contract_and_formats_nested_json():
    """Verify that generator uses task contract and formats nested JSON."""
    spec = PromptOptimizationSpec(
        description="Classer une liste.",
        required_variables=("items", "rule"),
        output_contract="Retourner results avec les catégories.",
        rules="Garder chaque catégorie valide.",
        candidate_strategies=("Traiter les catégories ambiguës.",),
    )
    llm = FakeLLM(json.dumps({"prompt": '{{items}} {rule}\n{"results":{"kind":"a"}}'}))

    (candidate,) = await PromptCandidateGenerator(llm).generate(spec=spec, optimization_context={}, candidate_count=1)

    assert "{items}, {rule}" in llm.prompts[0]
    for instruction in (spec.description, spec.output_contract, spec.rules, *spec.candidate_strategies):
        assert instruction in llm.prompts[0]
    assert "titre HTML" not in llm.prompts[0]
    validate_prompt_template(candidate.template, spec.required_variables, task_name="fake")
    assert candidate.template.format(items="[]", rule="Classer") == '[] Classer\n{"results":{"kind":"a"}}'
    assert normalize_prompt_template(candidate.template, spec.required_variables) == candidate.template


@pytest.mark.parametrize("field", ["{unknown}", "{items[0]}", "{items!r}", "{items:>20}", "{{items}}"])
def test_validation_rejects_fields_outside_the_declared_contract(field):
    """Verify that validation rejects fields outside the declared contract.

    Args:
        field: Scenario value for field.
    """
    with pytest.raises(ValueError):
        validate_prompt_template(field, ("items",), task_name="fake")
