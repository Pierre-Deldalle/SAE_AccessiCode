"""Tests du pont interface -> moteur et du rendu des résultats (sans navigateur)."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from accessi_code.models.audit_result import CriterionResult
from accessi_code.models.result import Finding, TestStatus
from accessi_code.models.result import TestResult as Result
from accessi_code.rgaa.themes import THEMES_BY_NUMBER
from accessi_code.service.audit_orchestrator import AuditRequestError
from accessi_code.service.theme_summary import ThemeState, ThemeSummary
from accessi_code.ui.audit_bridge import build_audit_request, run_audit_from_ui, uploaded_paths
from accessi_code.ui.results_view import SCORE_CSS, build_theme_detail, card_classes, card_label


def test_uploaded_paths_accepts_gradio_formats():
    """Verify that uploaded paths accepts gradio formats."""
    assert uploaded_paths(None) == ()
    assert uploaded_paths("a.html") == (Path("a.html"),)
    assert uploaded_paths(["a.html", None, SimpleNamespace(name="b.css")]) == (Path("a.html"), Path("b.css"))


def test_build_audit_request_parses_labels_and_url():
    """Verify the build audit request parses labels and URL scenario."""
    request = build_audit_request("  ", ["a.html"], ["1. Images", "6. Liens", "inconnu"])
    assert request.themes == {1, 6}
    assert request.url is None
    assert request.files == (Path("a.html"),)


class FakeOrchestrator:
    """Model the orchestrator dependency used by these scenarios."""

    def __init__(self, error: Exception):
        """Initialize the fake orchestrator test double with the supplied state.

        Args:
            error: Exception used to exercise the failure path.
        """
        self.error = error

    async def run(self, request, on_progress=None, **_options):
        """Simulate check execution for the scenario.

        Args:
            request: Scenario value for request.
            on_progress: Scenario value for on progress.
            **_options: Scenario value for options.
        """
        raise self.error


@pytest.mark.asyncio
async def test_request_error_is_returned_as_message():
    """Verify that request error is returned as message."""
    outcome = await run_audit_from_ui(None, [], ["1. Images"], FakeOrchestrator(AuditRequestError("Importez un HTML")))
    assert outcome.error == "Importez un HTML"
    assert outcome.summaries == ()


@pytest.mark.asyncio
async def test_unexpected_error_does_not_crash_ui():
    """Verify that unexpected error does not crash ui."""
    outcome = await run_audit_from_ui(None, [], ["1. Images"], FakeOrchestrator(OSError("disque plein")))
    assert "disque plein" in outcome.error


def test_card_classes_score_and_states():
    """Verify the card classes score and states scenario."""
    theme = THEMES_BY_NUMBER[6]
    scored = ThemeSummary(theme, ThemeState.SCORED, score=81)
    assert "theme-score-81" in card_classes(scored)
    assert "theme-status-success" in card_classes(scored)

    review = ThemeSummary(theme, ThemeState.NEEDS_REVIEW)
    assert "theme-score-needs_review" in card_classes(review)
    assert "theme-status-review" in card_classes(review)

    # Toutes les classes utilisées ont une règle CSS générée.
    for state in ThemeState:
        summary = ThemeSummary(theme, state, score=0 if state == ThemeState.SCORED else None)
        score_class = next(c for c in card_classes(summary) if c.startswith("theme-score-") and c != "theme-score-word")
        assert f".{score_class} " in SCORE_CSS


def test_detail_lists_tests_findings_and_escapes_html():
    """Verify that detail lists tests findings and escapes HTML."""
    finding = Finding(
        element='<a href="/x">*clic*</a>',
        message="Lien sans intitulé $x$",
        recommendation="Ajouter un intitulé.",
    )
    test = Result("6.2.1", "6.2", TestStatus.FAIL, "1 lien vide", findings=[finding], tested_elements=3)
    review = Result("6.1.1", "6.1", TestStatus.NEEDS_REVIEW, "Pertinence à juger")
    summary = ThemeSummary(
        THEMES_BY_NUMBER[6],
        ThemeState.SCORED,
        score=0,
        criteria=(
            CriterionResult("6.1", TestStatus.NEEDS_REVIEW, "", [review]),
            CriterionResult("6.2", TestStatus.FAIL, "", [test]),
        ),
        criteria_counts={TestStatus.FAIL: 1, TestStatus.NEEDS_REVIEW: 1},
    )

    detail = build_theme_detail(summary)

    assert "Test 6.2.1" in detail and "Non conforme" in detail
    assert "Ajouter un intitulé." in detail
    assert "Critères à vérifier manuellement" in detail
    assert '<a href="/x"' not in detail  # HTML de la page auditée neutralisé…
    assert "&lt;a href=&quot;/x&quot;&gt;" in detail  # … et affiché tel quel.
    assert "$x$" not in detail  # Pas d'interprétation LaTeX.


def test_detail_for_not_implemented_theme_says_not_audited():
    """Verify the detail for not implemented theme says not audited scenario."""
    detail = build_theme_detail(ThemeSummary(THEMES_BY_NUMBER[2], ThemeState.NOT_IMPLEMENTED))
    assert "pas encore de test automatisé" in detail
    assert "%" not in detail


def _summary_with(statuses):
    """Provide the summary with fixture or helper used by this scenario.

    Args:
        statuses: Scenario value for statuses.

    Returns:
        The result or test double prepared for the scenario.
    """
    criteria = tuple(
        CriterionResult(criterion_id=f"8.{index}", status=status, summary="", tests=[])
        for index, status in enumerate(statuses, start=1)
    )
    counts = {}
    for status in statuses:
        counts[status] = counts.get(status, 0) + 1
    passed, failed = counts.get(TestStatus.PASS, 0), counts.get(TestStatus.FAIL, 0)
    return ThemeSummary(
        THEMES_BY_NUMBER[8],
        ThemeState.SCORED,
        score=round(100 * passed / (passed + failed)),
        criteria=criteria,
        criteria_counts=counts,
    )


def test_card_shows_the_basis_of_the_score():
    """Verify the card shows the basis of the score scenario."""
    summary = _summary_with(
        [TestStatus.PASS, TestStatus.PASS, TestStatus.FAIL, TestStatus.NEEDS_REVIEW, TestStatus.NOT_APPLICABLE]
    )

    label = card_label(summary)

    assert label.splitlines() == ["8. Éléments obligatoires", "Calculé sur 3 critère(s) sur 4"]
    assert "theme-incomplete" not in card_classes(summary)


def test_card_flags_incomplete_results():
    # 3 critères conformes, 7 non évalués (IA indisponible) : 100 % mais incomplet.
    """Verify that card flags incomplete results."""
    summary = _summary_with([TestStatus.PASS] * 3 + [TestStatus.ERROR] * 4 + [TestStatus.NOT_TESTED] * 3)

    assert summary.score == 100
    assert "⚠ Résultat incomplet" in card_label(summary)
    assert "Calculé sur 3 critère(s) sur 10" in card_label(summary)
    assert "theme-incomplete" in card_classes(summary)
    assert "7 critère(s) n'ont pas pu être évalués" in build_theme_detail(summary)
