import asyncio

from bs4 import BeautifulSoup

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.registry import TestRegistry
from accessi_code.rgaa.runner import TestRunner
from accessi_code.rgaa.tests.theme_12_navigation.criterion_12_3 import Test1231, Test1232, Test1233


def ctx(context_factory, href="index.html", label="Accueil"):
    """Provide the ctx fixture or helper used by this scenario.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        href: Scenario value for href.
        label: Scenario value for label.

    Returns:
        The result or test double prepared for the scenario.
    """
    c = context_factory("<html><h1>Accueil</h1></html>")
    c.page_doms["plan.html"] = BeautifulSoup(
        f'<html><h1>Plan du site</h1><a href="{href}">{label}</a></html>', "html.parser"
    )
    return c


def test_1231_pass(context_factory, run_rgaa):
    """Verify the pass scenario for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory)
    c.site_inventory_complete = True
    assert run_rgaa(Test1231(), c).status == Status.PASS


def test_1231_review(context_factory, run_rgaa):
    """Verify the review scenario for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1231(), ctx(context_factory)).status == Status.NEEDS_REVIEW


def test_1232_pass(context_factory, run_rgaa):
    """Verify the pass scenario for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1232(), ctx(context_factory)).status == Status.PASS


def test_1232_fail(context_factory, run_rgaa):
    """Verify the fail scenario for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1232(), ctx(context_factory, "#missing")).status == Status.FAIL


def test_1232_review(context_factory, run_rgaa):
    """Verify the review scenario for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1232(), ctx(context_factory, "https://example.org/")).status == Status.NEEDS_REVIEW


def test_1233_pass(context_factory, run_rgaa):
    """Verify the pass scenario for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory)
    c.navigation_evidence["12.3.3"] = {"labels_match_destinations": {"index.html": True}}
    assert run_rgaa(Test1233(), c).status == Status.PASS


def test_1233_fail(context_factory, run_rgaa):
    """Verify the fail scenario for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = ctx(context_factory)
    c.navigation_evidence["12.3.3"] = {"labels_match_destinations": {"index.html": False}}
    assert run_rgaa(Test1233(), c).status == Status.FAIL


def test_1233_exact_heading_pass_without_ai(context_factory, run_rgaa):
    """Verify the exact heading pass without AI scenario for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1233(), ctx(context_factory)).status == Status.PASS


def test_1233_review_when_heading_does_not_match(context_factory, run_rgaa):
    """Verify that review when heading does not match for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1233(), ctx(context_factory, label="Découvrir le site")).status == Status.NEEDS_REVIEW


def test_no_sitemap_na(context_factory, run_rgaa):
    """Verify the no sitemap na scenario for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = context_factory("<main>Accueil</main>")
    c.site_inventory_complete = True
    assert run_rgaa(Test1232(), c).status == Status.NOT_APPLICABLE


def test_1232_fail_is_located_in_the_sitemap_file(context_factory, run_rgaa):
    """Verify that fail is located in the sitemap file for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = context_factory("<html><h1>Accueil</h1></html>")
    c.page_doms["plan.html"] = BeautifulSoup(
        '<html>\n<h1>Plan du site</h1>\n<ul>\n<li><a href="#absent">Absent</a></li>\n</ul>\n</html>', "html.parser"
    )
    result = run_rgaa(Test1232(), c)
    assert result.status == Status.FAIL
    note = result.findings[0]
    assert (note.file, note.line, note.snippet) == ("plan.html", 4, '<a href="#absent">Absent</a>')


def test_runner_keeps_the_sitemap_file(context_factory):
    """Verify that runner keeps the sitemap file for criterion 12.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
    """
    c = ctx(context_factory, "#missing")
    [result] = asyncio.run(TestRunner(TestRegistry([Test1232()])).run_all(c))
    assert [note.file for note in result.findings] == ["plan.html"]
