"""Critère RGAA 11.3 : cohérence des étiquettes de champs de même fonction."""

from bs4 import BeautifulSoup

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_11_forms.criterion_11_3 import Test1131, Test1132
from tests.ai_fakes import relevance, text_services

SAME = (
    '<label for="a">Courriel</label><input id="a" type="email" autocomplete="email">'
    '<label for="b">courriel</label><input id="b" type="email" autocomplete="email">'
)
DIFFERENT = (
    '<label for="a">Courriel</label><input id="a" autocomplete="email">'
    '<label for="b">Adresse e-mail</label><input id="b" autocomplete="email">'
)


def dom(html: str) -> BeautifulSoup:
    """Provide the DOM fixture or helper used by this scenario.

    Args:
        html: HTML input for this scenario.

    Returns:
        The result or test double prepared for the scenario.
    """
    return BeautifulSoup(html, "html.parser")


def test_1131_no_repeated_function_is_not_applicable(context_factory, run_rgaa):
    """Verify that no repeated function is not applicable for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<label for="a">Nom</label><input id="a" name="nom">'
    assert run_rgaa(Test1131(), context_factory(html), text_services()).status == Status.NOT_APPLICABLE


def test_1131_identical_labels_pass_without_ai(context_factory, run_rgaa):
    """Verify the identical labels pass without AI scenario for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = text_services()
    assert run_rgaa(Test1131(), context_factory(SAME), ai).status == Status.PASS
    ai.text_relevance_analyzer.analyze_relevance.assert_not_called()


def test_1131_different_labels_judged_coherent(context_factory, run_rgaa):
    """Verify the different labels judged coherent scenario for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = text_services(relevance_answer=relevance(True))
    assert run_rgaa(Test1131(), context_factory(DIFFERENT), ai).status == Status.PASS
    kind, items = ai.text_relevance_analyzer.analyze_relevance.call_args.args
    assert kind == "label_consistency"
    assert items[0].text == "« Courriel » / « Adresse e-mail »"


def test_1131_different_labels_judged_incoherent(context_factory, run_rgaa):
    """Verify the different labels judged incoherent scenario for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = text_services(relevance_answer=relevance(False))
    assert run_rgaa(Test1131(), context_factory(DIFFERENT), ai).status == Status.FAIL


def test_1131_low_confidence_no_ai_and_error(context_factory, run_rgaa):
    """Verify the low confidence, unavailable AI and execution errors receive distinct outcomes scenario for
    criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    low = text_services(relevance_answer=relevance(False, confidence="low"))
    assert run_rgaa(Test1131(), context_factory(DIFFERENT), low).status == Status.NEEDS_REVIEW
    assert run_rgaa(Test1131(), context_factory(DIFFERENT)).status == Status.NEEDS_REVIEW
    broken = text_services(relevance_answer=RuntimeError("panne"))
    assert run_rgaa(Test1131(), context_factory(DIFFERENT), broken).status == Status.ERROR


def test_1131_missing_labels_are_left_to_11_1(context_factory, run_rgaa):
    """Verify that missing labels are left to 11 1 for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<input autocomplete="email"><label for="b">Courriel</label><input id="b" autocomplete="email">'
    assert run_rgaa(Test1131(), context_factory(html), text_services()).status == Status.NOT_APPLICABLE


def test_1132_compares_labels_across_pages(context_factory, run_rgaa):
    """Verify the compares labels across pages scenario for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory("<p>Accueil</p>")
    context.page_doms = {
        "index.html": dom('<label for="a">Courriel</label><input id="a" autocomplete="email">'),
        "contact.html": dom('<label for="b">Téléphone</label><input id="b" autocomplete="email">'),
    }
    result = run_rgaa(Test1132(), context, text_services(relevance_answer=relevance(False)))
    assert result.status == Status.FAIL
    assert result.metadata["pages_analyzed"] == 2


def test_1132_identical_labels_across_pages_pass(context_factory, run_rgaa):
    """Verify the identical labels across pages pass scenario for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory("<p>Accueil</p>")
    page = '<label for="a">Courriel</label><input id="a" autocomplete="email">'
    context.page_doms = {"index.html": dom(page), "contact.html": dom(page)}
    assert run_rgaa(Test1132(), context, text_services()).status == Status.PASS


def test_1132_single_page_not_tested(context_factory, run_rgaa):
    """Verify the single page not tested scenario for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory(SAME)
    context.page_doms = {"index.html": context.dom}
    assert run_rgaa(Test1132(), context, text_services()).status == Status.NOT_TESTED


def test_1132_single_page_site_is_not_applicable(context_factory, run_rgaa):
    """Verify that single page site is not applicable for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory(SAME)
    context.page_doms = {"index.html": context.dom}
    context.site_inventory_complete = True
    assert run_rgaa(Test1132(), context, text_services()).status == Status.NOT_APPLICABLE


def test_1131_fail_gives_line_and_snippet(context_factory, run_rgaa):
    """Verify that a failing check includes the source line and code excerpt for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = f"<p>Intro</p>\n{DIFFERENT}"
    finding = run_rgaa(Test1131(), context_factory(html), text_services(relevance_answer=relevance(False))).findings[0]
    assert (finding.line, finding.snippet, finding.file) == (2, '<input id="a" autocomplete="email">', None)


def test_1132_fail_points_to_the_file_of_the_other_page(context_factory, run_rgaa):
    """Verify the fail points to the file of the other page scenario for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory("<p>Accueil</p>")
    context.page_doms = {
        "pages/contact.html": dom(
            '<p>Contact</p>\n<label for="b">Téléphone</label><input id="b" autocomplete="email">'
        ),
        "index.html": dom('<label for="a">Courriel</label><input id="a" autocomplete="email">'),
    }
    result = run_rgaa(Test1132(), context, text_services(relevance_answer=relevance(False)))
    finding = result.findings[0]
    assert (finding.file, finding.line, finding.snippet) == (
        "pages/contact.html",
        2,
        '<input id="b" autocomplete="email">',
    )
    assert [(entry["file"], entry["line"]) for entry in finding.evidence["labels"]] == [
        ("pages/contact.html", 2),
        ("index.html", 1),
    ]


def test_1131_ai_suggestion_is_proposed_on_fail(context_factory, run_rgaa):
    """Verify that a failing result includes the correction proposed by the model for criterion 11.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = text_services(relevance_answer=relevance(False, suggestion="Adresse e-mail"))
    finding = run_rgaa(Test1131(), context_factory(DIFFERENT), ai).findings[0]
    assert finding.recommendation.endswith("Proposition : « Adresse e-mail ».")
