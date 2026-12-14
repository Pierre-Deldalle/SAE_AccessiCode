import pytest

from accessi_code.ai.analyzers.structure_analyzer import OllamaStructureAnalyzer
from accessi_code.ai.schemas import StructureCandidate
from tests.unit.ai.fakes import FakeModel, batch


@pytest.mark.asyncio
async def test_classify_candidates() -> None:
    """Verify the classify candidates scenario."""
    llm = FakeModel(
        batch(
            {"should_be_marked": True, "explanation": "Titre de section.", "confidence": "high"},
            {"should_be_marked": False, "explanation": "Mise en valeur.", "confidence": "medium"},
        )
    )
    analyzer = OllamaStructureAnalyzer(llm)

    results = await analyzer.classify_candidates(
        "heading",
        [StructureCandidate("Nos services"), StructureCandidate("important")],
    )

    assert [result.should_be_marked for result in results] == [True, False]
    assert "RGAA 9.1" in llm.prompts[0]


@pytest.mark.asyncio
async def test_list_and_quote_use_their_own_rules() -> None:
    """Verify the list and quote use their own rules scenario."""
    llm = FakeModel(
        batch({"should_be_marked": None, "explanation": "?", "confidence": "low"}),
        batch({"should_be_marked": None, "explanation": "?", "confidence": "low"}),
    )
    analyzer = OllamaStructureAnalyzer(llm)

    await analyzer.classify_candidates("list", [StructureCandidate("- un\n- deux")])
    await analyzer.classify_candidates("quote", [StructureCandidate("« Je viendrai », a-t-il dit.")])

    assert "RGAA 9.3" in llm.prompts[0]
    assert "RGAA 9.4" in llm.prompts[1]


@pytest.mark.asyncio
async def test_presentation_quote_suggestion_is_optional() -> None:
    """Verify that presentation quote suggestion is optional."""
    failure = {"should_be_marked": False, "explanation": "Texte courant.", "confidence": "high"}
    proposal = {"suggestion": " Remplacer blockquote par div. "}
    llm = FakeModel(
        batch(
            failure | proposal,
            failure | {"suggestion": ["div"]},
            failure,
            failure | proposal | {"should_be_marked": True},
            failure | proposal | {"confidence": "low"},
        )
    )
    analyzer = OllamaStructureAnalyzer(llm)

    items = [StructureCandidate(f"Passage {i}") for i in range(5)]
    results = await analyzer.classify_candidates("presentation_quote", items)

    assert [result.suggestion for result in results] == ["Remplacer blockquote par div.", None, None, None, None]
    assert [result.should_be_marked for result in results] == [False, False, False, True, False]
    assert results[-1].confidence == "low"
    assert "RGAA 8.9" in llm.prompts[0]
    assert "suggestion" in llm.prompts[0]


@pytest.mark.asyncio
async def test_unknown_kind_raises() -> None:
    """Verify that unknown kind raises."""
    with pytest.raises(ValueError):
        await OllamaStructureAnalyzer(FakeModel()).classify_candidates("table", [StructureCandidate("x")])


@pytest.mark.asyncio
async def test_heading_hierarchy_analysis() -> None:
    """Verify the heading hierarchy analysis scenario."""
    llm = FakeModel(
        {
            "relevant": False,
            "explanation": "Le h4 n'est rattaché à aucun h3.",
            "problems": ["h4 – Tarifs : saut depuis h2"],
            "confidence": "high",
        }
    )
    analyzer = OllamaStructureAnalyzer(llm)

    analysis = await analyzer.analyze_heading_hierarchy(
        [(1, "Accueil"), (2, "Nos offres"), (4, "Tarifs")],
        ["h2 → h4 : « Tarifs »"],
    )

    assert analysis.relevant is False
    assert analysis.problems == ["h4 – Tarifs : saut depuis h2"]
    assert "h4 – Tarifs" in llm.prompts[0]
    assert "h2 → h4" in llm.prompts[0]


@pytest.mark.asyncio
async def test_heading_hierarchy_is_cached() -> None:
    """Verify that heading hierarchy is cached."""
    llm = FakeModel({"relevant": True, "explanation": "Cohérente.", "confidence": "high"})
    analyzer = OllamaStructureAnalyzer(llm)
    outline = [(1, "Accueil"), (2, "Offres")]

    await analyzer.analyze_heading_hierarchy(outline, [])
    await analyzer.analyze_heading_hierarchy(outline, [])

    assert llm.call_count == 1
