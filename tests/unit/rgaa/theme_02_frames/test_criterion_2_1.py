"""Critère RGAA 2.1 : présence d'un titre de cadre."""

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_02_frames.criterion_2_1 import Test211


def test_no_frame_is_not_applicable(context_factory, run_rgaa):
    """Verify that no frame is not applicable for criterion 2.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test211(), context_factory("<p>Texte</p>")).status == Status.NOT_APPLICABLE


def test_iframe_with_title_passes(context_factory, run_rgaa):
    """Verify that iframe with title passes for criterion 2.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test211(), context_factory('<iframe src="m.html" title="Carte"></iframe>')).status == Status.PASS


def test_empty_title_is_present_for_2_1_1(context_factory, run_rgaa):
    # La pertinence d'un titre vide relève du test 2.2.1.
    """Verify that empty title is present for 2 1 1 for criterion 2.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test211(), context_factory('<iframe src="m.html" title=""></iframe>')).status == Status.PASS


def test_iframe_without_title_fails(context_factory, run_rgaa):
    """Verify that iframe without title fails for criterion 2.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    result = run_rgaa(Test211(), context_factory('<p>Carte</p>\n<iframe id="carte" src="m.html"></iframe>'))
    assert result.status == Status.FAIL
    assert result.findings[0].element == "iframe#carte"
    assert result.findings[0].line == 2
    assert result.findings[0].snippet == '<iframe id="carte" src="m.html"></iframe>'
    assert result.findings[0].recommendation == (
        "Ajouter un attribut title décrivant le contenu ou la fonction du cadre. "
        'Exemple : <iframe id="carte" src="m.html"> → '
        '<iframe id="carte" src="m.html" title="[contenu ou fonction du cadre]">'
    )


def test_frame_without_title_fails(context_factory, run_rgaa):
    """Verify that frame without title fails for criterion 2.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<frameset><frame src="a.html" title="Menu"><frame src="b.html"></frameset>'
    result = run_rgaa(Test211(), context_factory(html))
    assert result.status == Status.FAIL
    assert result.tested_elements == 2
    assert result.metadata["statuses"]["pass"] == 1
