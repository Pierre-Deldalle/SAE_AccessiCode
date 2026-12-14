from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_05_tables.criterion_5_1 import (
    Test511 as RGAA511,
)

SIMPLE_TABLE = """
<table>
    <tr>
        <th>Nom</th>
        <th>Prénom</th>
    </tr>
    <tr>
        <td>Dupont</td>
        <td>Jean</td>
    </tr>
</table>
"""


def complex_table(*, extra_attributes: str = "", caption: str = "") -> str:
    """Provide the complex table fixture or helper used by this scenario.

    Args:
        extra_attributes: Scenario value for extra attributes.
        caption: Scenario value for caption.

    Returns:
        The result or test double prepared for the scenario.
    """
    return f"""
    <table {extra_attributes}>
        {caption}
        <thead>
            <tr>
                <th rowspan="2" scope="col">Projet</th>
                <th colspan="2" scope="colgroup">Résultats</th>
            </tr>
            <tr>
                <th scope="col">Succès</th>
                <th scope="col">Erreurs</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <th scope="row">Projet A</th>
                <td>20</td>
                <td>2</td>
            </tr>
        </tbody>
    </table>
    """


def test_511_no_table_is_not_applicable(
    context_factory,
    run_rgaa,
):
    """Verify that no table is not applicable for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory("<main><p>Pas de tableau.</p></main>")

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.NOT_APPLICABLE
    assert result.tested_elements == 0


def test_511_simple_table_is_not_applicable(
    context_factory,
    run_rgaa,
):
    """Verify that simple table is not applicable for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory(SIMPLE_TABLE)

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.NOT_APPLICABLE


def test_511_complex_table_with_caption_passes(
    context_factory,
    run_rgaa,
):
    """Verify that complex table with caption passes for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = complex_table(caption=("<caption>Résultats par projet et par catégorie.</caption>"))
    context = context_factory(html)

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.PASS
    assert result.findings == []


def test_511_complex_table_without_summary_fails(
    context_factory,
    run_rgaa,
):
    """Verify that complex table without summary fails for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory(complex_table())

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.FAIL
    assert len(result.findings) == 1


def test_511_empty_caption_does_not_count_as_summary(
    context_factory,
    run_rgaa,
):
    """Verify that empty caption does not count as summary for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory(complex_table(caption="<caption>   </caption>"))

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.FAIL


def test_511_complex_table_with_valid_aria_describedby_passes(
    context_factory,
    run_rgaa,
):
    """Verify that complex table with valid ARIA describedby passes for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<p id="summary">Ce tableau regroupe les résultats par projet et par catégorie.</p>' + complex_table(
        extra_attributes='aria-describedby="summary"'
    )
    context = context_factory(html)

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.PASS


def test_511_missing_aria_describedby_target_does_not_count(
    context_factory,
    run_rgaa,
):
    """Verify that missing ARIA describedby target does not count for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory(complex_table(extra_attributes='aria-describedby="missing-summary"'))

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.FAIL


def test_511_html5_summary_attribute_is_not_accepted(
    context_factory,
    run_rgaa,
):
    """Verify that html5 summary attribute is not accepted for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<!DOCTYPE html>" + complex_table(extra_attributes='summary="Résumé historique du tableau"')
    context = context_factory(html)

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.FAIL


def test_511_pre_html5_summary_attribute_is_accepted(
    context_factory,
    run_rgaa,
):
    """Verify that pre html5 summary attribute is accepted for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    doctype = '<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01//EN" "http://www.w3.org/TR/html4/strict.dtd">'
    html = doctype + complex_table(extra_attributes='summary="Structure du tableau par projet"')
    context = context_factory(html, doctype=doctype)

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.PASS


def test_511_presentation_table_is_outside_scope(
    context_factory,
    run_rgaa,
):
    """Verify that presentation table is outside scope for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory(complex_table(extra_attributes='role="presentation"'))

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.NOT_APPLICABLE


def test_511_one_missing_summary_makes_the_test_fail(
    context_factory,
    run_rgaa,
):
    """Verify the one missing summary makes the test fail scenario for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = complex_table(caption="<caption>Résumé du premier tableau</caption>") + complex_table()
    context = context_factory(html)

    result = run_rgaa(RGAA511(), context)

    assert result.status == Status.FAIL
    assert len(result.findings) == 1


def test_511_finding_locates_the_table(context_factory, run_rgaa):
    """Verify the finding locates the table scenario for criterion 5.1.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = (
        '<p>Ventes</p>\n<table id="ventes">\n'
        '<tr><th rowspan="2">Produit</th><th colspan="2">Semestre</th></tr>\n'
        "<tr><th>S1</th><th>S2</th></tr>\n</table>"
    )
    result = run_rgaa(RGAA511(), context_factory(html))
    assert result.status == Status.FAIL
    assert result.findings[0].line == 2
    assert result.findings[0].snippet.startswith('<table id="ventes"> <tr><th rowspan="2">Produit</th>')
