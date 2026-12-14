"""Vérification visuelle de la capture d'écran (3.1.visuel et 10.9.visuel)."""

from unittest.mock import AsyncMock, Mock

import pytest
from PIL import Image

from accessi_code.ai.schemas import ScreenshotObservation as Seen
from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.default_registry import build_default_registry
from accessi_code.rgaa.tests.theme_03_colors.criterion_3_1 import Test31Visual
from accessi_code.rgaa.tests.theme_10_presentation_information.criterion_10_9 import Test109Visual
from accessi_code.service.audit_services import AuditServices

FORM = """
<main>
  <form>
    <p id="aide">Champs obligatoires</p>
    <label>Nom <input name="nom"></label>
  </form>
</main>
"""


def with_screenshot(context, height=1500):
    """Provide the with screenshot fixture or helper used by this scenario.

    Args:
        context: Audit context prepared for this scenario.
        height: Scenario value for height.

    Returns:
        The result or test double prepared for the scenario.
    """
    path = context.workspace_path / "captures" / "page-entiere.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (300, height), "white").save(path)
    context.screenshots = [path]
    return context


def vision(*answers):
    """Analyseur sensoriel factice : une réponse (liste ou exception) par partie de capture."""
    analyzer = Mock()
    analyzer.vlm = object()
    analyzer.analyze_screenshot = AsyncMock(side_effect=list(answers))
    return AuditServices(sensory_analyzer=analyzer)


def test_both_visual_tests_are_registered():
    """Verify that both visual tests are registered."""
    ids = {test.test_id for test in build_default_registry()}
    assert {"3.1.visuel", "10.9.visuel"} <= ids


@pytest.mark.parametrize("test_class", [Test31Visual, Test109Visual])
def test_without_screenshot_is_not_applicable(test_class, context_factory, run_rgaa):
    """Verify that without screenshot is not applicable.

    Args:
        test_class: RGAA check class exercised by this scenario.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    services = vision()
    result = run_rgaa(test_class(), context_factory(FORM), services)

    assert result.status == Status.NOT_APPLICABLE
    assert "saisissez le lien" in result.summary
    services.sensory_analyzer.analyze_screenshot.assert_not_called()


def test_observation_is_located_in_code_and_needs_review(context_factory, run_rgaa):
    """Verify that observation is located in code and needs review.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = with_screenshot(context_factory(FORM))
    services = vision(
        [Seen("les champs obligatoires sont signalés seulement en rouge", "Champs obligatoires", "high")],
        [Seen("même chose, vue dans le chevauchement", "champs  OBLIGATOIRES", "high")],
    )

    result = run_rgaa(Test31Visual(), context, services)

    assert result.status == Status.NEEDS_REVIEW
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.element == "p#aide"
    assert finding.line is not None
    assert "Repéré sur la capture d'écran" in finding.message
    assert finding.evidence["source"] == "screenshot"
    calls = services.sensory_analyzer.analyze_screenshot.call_args_list
    assert [call.args[0] for call in calls] == ["color", "color"]
    assert [call.args[2:] for call in calls] == [(1, 2), (2, 2)]


def test_observation_without_matching_text_points_to_screenshot_part(context_factory, run_rgaa):
    """Verify the observation without matching text points to screenshot part scenario.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = with_screenshot(context_factory(FORM), height=800)
    services = vision([Seen("icône ronde sans texte", "", "high")])

    result = run_rgaa(Test109Visual(), context, services)

    assert result.status == Status.NEEDS_REVIEW
    assert result.findings[0].file == "Capture d'écran de la page, partie 1 sur 1"
    assert result.findings[0].line is None
    assert services.sensory_analyzer.analyze_screenshot.call_args.args[0] == "shape_size_position"


def test_nothing_seen_or_not_confident_is_not_applicable(context_factory, run_rgaa):
    """Verify that nothing seen or not confident is not applicable.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = with_screenshot(context_factory(FORM))
    services = vision([], [Seen("peut-être", "Nom", "low"), Seen("charte graphique", "Nom", "medium")])

    result = run_rgaa(Test31Visual(), context, services)

    assert result.status == Status.NOT_APPLICABLE
    assert "2 partie(s) observée(s)" in result.summary
    assert result.metadata["ignored_not_confident"] == 2


def test_model_error_on_one_part_is_reported(context_factory, run_rgaa):
    """Verify that model error on one part is reported.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = with_screenshot(context_factory(FORM))
    services = vision(RuntimeError("délai dépassé"), [])

    result = run_rgaa(Test31Visual(), context, services)

    assert result.status == Status.ERROR
    assert "partie 1" in result.findings[0].message


def test_without_vision_model_needs_review(context_factory, run_rgaa):
    """Verify the without vision model needs review scenario.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = with_screenshot(context_factory(FORM))
    result = run_rgaa(Test31Visual(), context, AuditServices())

    assert result.status == Status.NEEDS_REVIEW
    assert result.findings[0].evidence["reason"] == "unavailable"
