from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_12_navigation.criterion_12_1 import Test1211


def test_two_navigation_means_pass(context_factory, run_rgaa):
    """Verify the two navigation means pass scenario for criterion 12.10.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = context_factory(
        '<html><nav><a href="/">Accueil</a></nav><form role="search"><input type="search"></form></html>'
    )
    assert run_rgaa(Test1211(), c).status == Status.PASS


def test_unknown_site_review(context_factory, run_rgaa):
    """Verify the unknown site review scenario for criterion 12.10.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = context_factory("<html><main>Bonjour</main></html>")
    assert run_rgaa(Test1211(), c).status == Status.NEEDS_REVIEW


def test_complete_site_missing_fail(context_factory, run_rgaa):
    """Verify the complete site missing fail scenario for criterion 12.10.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = context_factory("<html><main>Bonjour</main></html>")
    c.page_doms["other.html"] = c.dom
    c.site_inventory_complete = True
    assert run_rgaa(Test1211(), c).status == Status.FAIL


def test_single_page_na(context_factory, run_rgaa):
    """Verify the single page na scenario for criterion 12.10.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = context_factory("<html><main>Bonjour</main></html>")
    c.site_inventory_complete = True
    assert run_rgaa(Test1211(), c).status == Status.NOT_APPLICABLE


def test_fail_is_located_on_the_audited_page(context_factory, run_rgaa):
    """Verify that fail is located on the audited page for criterion 12.10.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = context_factory('<html lang="fr">\n<main>Bonjour</main>\n</html>')
    c.page_doms["other.html"] = c.dom
    c.site_inventory_complete = True
    [note] = run_rgaa(Test1211(), c).findings
    assert (note.line, note.snippet, note.file) == (1, '<html lang="fr"> <main>Bonjour</main> </html>', None)
