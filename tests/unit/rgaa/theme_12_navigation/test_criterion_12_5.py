import pytest
from bs4 import BeautifulSoup

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_12_navigation.criterion_12_4 import Test1241, Test1242, Test1243


def ctx(context_factory, second=None):
    """Provide the ctx fixture or helper used by this scenario.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        second: Scenario value for second.

    Returns:
        The result or test double prepared for the scenario.
    """
    html = '<html><header><a href="plan.html">Plan du site</a></header><main>Texte</main></html>'
    c = context_factory(html)
    c.page_doms["page2.html"] = BeautifulSoup(second or html, "html.parser")
    return c


@pytest.mark.parametrize("cls", [Test1241, Test1243])
def test_dom_pass(context_factory, run_rgaa, cls):
    """Verify the DOM pass scenario for criterion 12.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(cls(), ctx(context_factory)).status == Status.PASS


def test_visual_pass(context_factory, run_rgaa):
    """Verify the visual pass scenario for criterion 12.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory)
    c.navigation_evidence["12.4.2"] = {"same_visual_position": True}
    assert run_rgaa(Test1242(), c).status == Status.PASS


def test_visual_review(context_factory, run_rgaa):
    """Verify the visual review scenario for criterion 12.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1242(), ctx(context_factory)).status == Status.NEEDS_REVIEW


def test_visual_fail(context_factory, run_rgaa):
    """Verify the visual fail scenario for criterion 12.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory)
    c.navigation_evidence["12.4.2"] = {"same_visual_position": False}
    assert run_rgaa(Test1242(), c).status == Status.FAIL


def test_missing_link_fail(context_factory, run_rgaa):
    """Verify the missing link fail scenario for criterion 12.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory, "<html><main>Sans plan</main></html>")
    assert run_rgaa(Test1241(), c).status == Status.FAIL


def test_one_page_na(context_factory, run_rgaa):
    """Verify the one page na scenario for criterion 12.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1241(), context_factory('<a href="plan.html">Plan du site</a>')).status == Status.NOT_APPLICABLE


def test_missing_link_fail_is_located_on_the_page_without_link(context_factory, run_rgaa):
    """Verify that missing link fail is located on the page without link for criterion 12.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory, '<html lang="fr">\n<main>Sans plan</main>\n</html>')
    result = run_rgaa(Test1241(), c)
    assert result.status == Status.FAIL
    note = result.findings[0]
    assert (note.file, note.line, note.snippet) == ("page2.html", 1, '<html lang="fr"> <main>Sans plan</main> </html>')
    assert note.evidence["pages"] == ["page2.html"]


def test_visual_fail_is_located_on_the_link_of_the_audited_page(context_factory, run_rgaa):
    """Verify that visual fail is located on the link of the audited page for criterion 12.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<html>\n<header>\n<a href="plan.html">Plan du site</a>\n</header>\n</html>'
    c = context_factory(html)
    c.page_doms["page2.html"] = BeautifulSoup(html, "html.parser")
    c.navigation_evidence["12.4.2"] = {"same_visual_position": False}
    note = run_rgaa(Test1242(), c).findings[0]
    assert (note.file, note.line, note.snippet) == (None, 3, '<a href="plan.html">Plan du site</a>')
