import pytest

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_12_navigation.criterion_12_11 import Test12111


@pytest.mark.parametrize("value,expected", [(True, Status.PASS), (False, Status.FAIL), (None, Status.NEEDS_REVIEW)])
def test_panels(context_factory, run_rgaa, value, expected):
    """Verify the panels scenario for criterion 12.2.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
        value: Input value selected for this scenario.
        expected: Expected output or verdict for this scenario.
    """
    c = context_factory("<button>Ouvrir</button>")
    c.navigation_evidence["12.11.1"] = {"interactive_additional_contents": [{"keyboard_reachable": value}]}
    assert run_rgaa(Test12111(), c).status == expected


def test_na(context_factory, run_rgaa):
    """Verify the na scenario for criterion 12.2.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test12111(), context_factory("<p>Texte</p>")).status == Status.NOT_APPLICABLE


def test_script_review(context_factory, run_rgaa):
    """Verify the script review scenario for criterion 12.2.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test12111(), context_factory("<script>foo()</script>")).status == Status.NEEDS_REVIEW


def test_fail_is_located_on_the_document(context_factory, run_rgaa):
    """Verify that fail is located on the document for criterion 12.2.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = context_factory('<html lang="fr">\n<button>Ouvrir</button>\n</html>')
    c.navigation_evidence["12.11.1"] = {"interactive_additional_contents": [{"keyboard_reachable": False}]}
    result = run_rgaa(Test12111(), c)
    assert result.status == Status.FAIL
    assert (result.findings[0].line, result.findings[0].snippet) == (
        1,
        '<html lang="fr"> <button>Ouvrir</button> </html>',
    )


def test_review_is_located_on_the_trigger(context_factory, run_rgaa):
    """Verify that review is located on the trigger for criterion 12.2.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    c = context_factory('<p>Texte</p>\n<button aria-haspopup="menu">Menu</button>\n<script>foo()</script>')
    [note] = run_rgaa(Test12111(), c).findings
    assert (note.line, note.snippet) == (2, '<button aria-haspopup="menu">Menu</button>')
