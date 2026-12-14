import pytest

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.default_registry import build_default_registry
from accessi_code.rgaa.tests.theme_04_multimedia.criterion_4_3 import Test431, Test432


def test_431_video_without_subtitle_candidates_needs_review(context_factory, run_rgaa):
    """Verify the video without subtitle candidates needs review scenario for criterion 4.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    result = run_rgaa(Test431(), context_factory('<video src="interview.mp4"></video>'))

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1
    assert result.findings[0].recommendation


def test_431_caption_track_and_adjacent_alternative_need_content_review(context_factory, run_rgaa):
    """Verify the caption track and adjacent alternative need content review scenario for criterion 4.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = (
        '<video id="interview" src="interview.mp4">'
        '<track kind="captions" src="captions.vtt">'
        '</video><a href="version.html">Version sous-titrée</a>'
    )

    result = run_rgaa(Test431(), context_factory(html))

    assert result.status == Status.NEEDS_REVIEW
    assert result.findings[0].element == "video#interview"
    assert result.findings[0].evidence == {
        "captions_track_candidates": 1,
        "adjacent_link_or_button_candidates": 1,
    }


@pytest.mark.parametrize(
    ("html", "expected_status"),
    [
        ('<video><track kind="captions" src="captions.vtt"></video>', Status.PASS),
        ('<video><track kind="caption" src="captions.vtt"></video>', Status.FAIL),
        ('<video><track kind="subtitles" src="subtitles.vtt"></video>', Status.FAIL),
        ('<video><track kind="captions"></video>', Status.NOT_APPLICABLE),
        ("<video></video>", Status.NOT_APPLICABLE),
    ],
)
def test_432_checks_caption_track_kind(context_factory, run_rgaa, html, expected_status):
    """Verify the checks caption track kind scenario for criterion 4.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
        html: HTML input for this scenario.
        expected_status: Scenario value for expected status.
    """
    result = run_rgaa(Test432(), context_factory(html))

    assert result.status == expected_status
    assert result.tested_elements == (1 if expected_status in {Status.PASS, Status.FAIL} else 0)


def test_432_mixed_caption_track_kinds_fail(context_factory, run_rgaa):
    """Verify the mixed caption track kinds fail scenario for criterion 4.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<video><track kind="captions" src="captions-en.vtt"><track kind="caption" src="captions-fr.vtt"></video>'

    result = run_rgaa(Test432(), context_factory(html))

    assert result.status == Status.FAIL
    assert result.metadata["passed_count"] == 0
    assert result.metadata["failed_count"] == 1


def test_criterion_43_tests_are_registered_in_official_order():
    """Verify that criterion 43 tests are registered in official order for criterion 4.3."""
    test_ids = [test.test_id for test in build_default_registry().get_all() if test.criterion_id == "4.3"]

    assert test_ids == ["4.3.1", "4.3.2"]


def test_432_failure_points_to_wrong_track_line(context_factory, run_rgaa):
    """Verify the failure points to wrong track line scenario for criterion 4.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = (
        "<video src='film.mp4'>\n"
        "  <track kind='captions' src='fr.vtt'>\n"
        "  <track kind='subtitles' src='en.vtt'>\n"
        "</video>"
    )

    result = run_rgaa(Test432(), context_factory(html))

    assert result.status == Status.FAIL
    assert result.findings[0].line == 3
    assert result.findings[0].snippet == '<track kind="subtitles" src="en.vtt">'


def test_432_failure_recommendation_shows_corrected_track(context_factory, run_rgaa):
    """Verify the failure recommendation shows corrected track scenario for criterion 4.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<video src='film.mp4'><track kind='subtitles' src='en.vtt' srclang='en'></video>"

    result = run_rgaa(Test432(), context_factory(html))

    assert result.findings[0].recommendation.endswith(
        'Exemple : <track kind="subtitles" src="en.vtt" srclang="en"> '
        '→ <track kind="captions" src="en.vtt" srclang="en">'
    )


def test_432_pass_has_no_example(context_factory, run_rgaa):
    """Verify that pass has no example for criterion 4.3.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<video src='film.mp4'><track kind='captions' src='fr.vtt'></video>"

    result = run_rgaa(Test432(), context_factory(html))

    assert result.findings[0].recommendation is None
