from bs4 import BeautifulSoup

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_12_navigation.criterion_12_2 import Test1221


def ctx(context_factory):
    """Provide the ctx fixture or helper used by this scenario.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.

    Returns:
        The result or test double prepared for the scenario.
    """
    html = '<html><header><nav aria-label="Menu"><a href="/">Accueil</a></nav></header><main>Page</main></html>'
    c = context_factory(html)
    c.page_doms["page2.html"] = BeautifulSoup(html, "html.parser")
    return c


def test_visual_proof_pass(context_factory, run_rgaa):
    """Verify the visual proof pass scenario for criterion 12.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory)
    c.navigation_evidence["12.2.1"] = {"same_visual_position": True}
    assert run_rgaa(Test1221(), c).status == Status.PASS


def test_visual_proof_fail(context_factory, run_rgaa):
    """Verify the visual proof fail scenario for criterion 12.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory)
    c.navigation_evidence["12.2.1"] = {"same_visual_position": False}
    assert run_rgaa(Test1221(), c).status == Status.FAIL


def test_no_visual_proof_review(context_factory, run_rgaa):
    """Verify the no visual proof review scenario for criterion 12.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1221(), ctx(context_factory)).status == Status.NEEDS_REVIEW


def test_one_page_na(context_factory, run_rgaa):
    """Verify the one page na scenario for criterion 12.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1221(), context_factory("<nav>Menu</nav>")).status == Status.NOT_APPLICABLE


def test_fail_is_located_on_the_menu_of_the_audited_page(context_factory, run_rgaa):
    """Verify that fail is located on the menu of the audited page for criterion 12.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<html>\n<header>\n<nav aria-label="Menu"><a href="/">Accueil</a></nav>\n</header>\n</html>'
    c = context_factory(html)
    c.page_doms["page2.html"] = BeautifulSoup(html, "html.parser")
    c.navigation_evidence["12.2.1"] = {"same_visual_position": False}
    result = run_rgaa(Test1221(), c)
    assert result.status == Status.FAIL
    note = result.findings[0]
    assert (note.line, note.snippet, note.file) == (3, '<nav aria-label="Menu"><a href="/">Accueil</a></nav>', None)
