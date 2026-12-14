import pytest
from bs4 import BeautifulSoup

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_12_navigation.criterion_12_5 import Test1251, Test1252, Test1253


def ctx(context_factory, second=None):
    """Provide the ctx fixture or helper used by this scenario.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        second: Scenario value for second.

    Returns:
        The result or test double prepared for the scenario.
    """
    html = '<html><header><form role="search"><input type="search"></form></header><main>Texte</main></html>'
    c = context_factory(html)
    c.page_doms["page2.html"] = BeautifulSoup(second or html, "html.parser")
    return c


@pytest.mark.parametrize("cls", [Test1251, Test1253])
def test_dom_pass(context_factory, run_rgaa, cls):
    """Verify the DOM pass scenario for criterion 12.6.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(cls(), ctx(context_factory)).status == Status.PASS


def test_visual_pass(context_factory, run_rgaa):
    """Verify the visual pass scenario for criterion 12.6.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory)
    c.navigation_evidence["12.5.2"] = {"same_visual_position": True}
    assert run_rgaa(Test1252(), c).status == Status.PASS


def test_visual_review(context_factory, run_rgaa):
    """Verify the visual review scenario for criterion 12.6.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1252(), ctx(context_factory)).status == Status.NEEDS_REVIEW


def test_visual_fail(context_factory, run_rgaa):
    """Verify the visual fail scenario for criterion 12.6.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory)
    c.navigation_evidence["12.5.2"] = {"same_visual_position": False}
    assert run_rgaa(Test1252(), c).status == Status.FAIL


def test_missing_search_fail(context_factory, run_rgaa):
    """Verify the missing search fail scenario for criterion 12.6.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory, "<html><main>Sans recherche</main></html>")
    assert run_rgaa(Test1251(), c).status == Status.FAIL


def test_one_page_na(context_factory, run_rgaa):
    """Verify the one page na scenario for criterion 12.6.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1251(), context_factory('<input type="search">')).status == Status.NOT_APPLICABLE


def test_missing_search_fail_is_located_on_the_page_without_search(context_factory, run_rgaa):
    """Verify that missing search fail is located on the page without search for criterion 12.6.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory, '<html lang="fr">\n<main>Sans recherche</main>\n</html>')
    result = run_rgaa(Test1251(), c)
    assert result.status == Status.FAIL
    note = result.findings[0]
    assert (note.file, note.line) == ("page2.html", 1)
    assert note.snippet == '<html lang="fr"> <main>Sans recherche</main> </html>'


def test_visual_fail_is_located_on_the_search_of_the_audited_page(context_factory, run_rgaa):
    """Verify that visual fail is located on the search of the audited page for criterion 12.6.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<html>\n<header>\n<form role="search"><input type="search"></form>\n</header>\n</html>'
    c = context_factory(html)
    c.page_doms["page2.html"] = BeautifulSoup(html, "html.parser")
    c.navigation_evidence["12.5.2"] = {"same_visual_position": False}
    note = run_rgaa(Test1252(), c).findings[0]
    assert (note.file, note.line, note.snippet) == (None, 3, '<form role="search"><input type="search"></form>')
