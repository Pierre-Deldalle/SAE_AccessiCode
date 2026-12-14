"""Critère RGAA 11.7 : pertinence des légendes de regroupement."""

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_11_forms.criterion_11_7 import Test1171
from tests.ai_fakes import relevance, text_services

GROUP = (
    "<fieldset><legend>Adresse de livraison</legend>"
    "<label for='r'>Rue</label><input id='r'><label for='v'>Ville</label><input id='v'></fieldset>"
)


def test_no_legend_is_not_applicable(context_factory, run_rgaa):
    """Verify that no legend is not applicable for criterion 11.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<fieldset><input><input></fieldset>"
    assert run_rgaa(Test1171(), context_factory(html), text_services()).status == Status.NOT_APPLICABLE


def test_relevant_legend_passes(context_factory, run_rgaa):
    """Verify that relevant legend passes for criterion 11.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = text_services(relevance_answer=relevance(True))
    assert run_rgaa(Test1171(), context_factory(GROUP), ai).status == Status.PASS
    kind, items = ai.text_relevance_analyzer.analyze_relevance.call_args.args
    assert kind == "fieldset_legend"
    assert items[0].text == "Adresse de livraison"
    assert "Rue, Ville" in items[0].context


def test_irrelevant_legend_fails(context_factory, run_rgaa):
    """Verify that irrelevant legend fails for criterion 11.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = text_services(relevance_answer=relevance(False))
    assert run_rgaa(Test1171(), context_factory(GROUP), ai).status == Status.FAIL


def test_low_confidence_no_ai_and_error(context_factory, run_rgaa):
    """Verify the low confidence, unavailable AI and execution errors receive distinct outcomes scenario for
    criterion 11.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    low = text_services(relevance_answer=relevance(True, confidence="low"))
    assert run_rgaa(Test1171(), context_factory(GROUP), low).status == Status.NEEDS_REVIEW
    assert run_rgaa(Test1171(), context_factory(GROUP)).status == Status.NEEDS_REVIEW
    broken = text_services(relevance_answer=RuntimeError("panne"))
    assert run_rgaa(Test1171(), context_factory(GROUP), broken).status == Status.ERROR


def test_fail_gives_line_and_snippet(context_factory, run_rgaa):
    """Verify that a failing check includes the source line and code excerpt for criterion 11.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = text_services(relevance_answer=relevance(False))
    finding = run_rgaa(Test1171(), context_factory(f"<p>Intro</p>\n{GROUP}"), ai).findings[0]
    assert finding.line == 2
    assert finding.snippet.startswith("<fieldset><legend>Adresse de livraison</legend>")


def test_ai_suggestion_is_proposed_on_fail(context_factory, run_rgaa):
    """Verify that a failing result includes the correction proposed by the model for criterion 11.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = text_services(relevance_answer=relevance(False, suggestion="Adresse de facturation"))
    finding = run_rgaa(Test1171(), context_factory(GROUP), ai).findings[0]
    assert finding.recommendation.endswith("Proposition : « Adresse de facturation ».")
