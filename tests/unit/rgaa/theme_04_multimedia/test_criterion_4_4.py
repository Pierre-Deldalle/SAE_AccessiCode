from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.default_registry import build_default_registry
from accessi_code.rgaa.tests.theme_04_multimedia.criterion_4_4 import Test441


def test_441_video_without_subtitles_is_not_applicable(context_factory, run_rgaa):
    """Verify that video without subtitles is not applicable for criterion 4.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<video src="movie.mp4"></video>'
    result = run_rgaa(Test441(), context_factory(html))

    assert result.status == Status.NOT_APPLICABLE
    assert result.tested_elements == 0


def test_441_video_with_caption_track_requires_review(context_factory, run_rgaa):
    """Verify that video with caption track requires review for criterion 4.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<video id="interview" src="interview.mp4"><track kind="captions" src="subtitles_fr.vtt"></video>'
    result = run_rgaa(Test441(), context_factory(html))

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1
    assert result.findings[0].element == "video#interview"
    assert result.findings[0].evidence["captions_tracks_count"] == 1
    assert result.findings[0].evidence["track_sources"] == ["subtitles_fr.vtt"]


def test_441_video_with_adjacent_alternative_requires_review(context_factory, run_rgaa):
    """Verify that video with adjacent alternative requires review for criterion 4.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<div><video src="presentation.mp4"></video><a href="subtitles.html">Version sous-titrée</a></div>'
    result = run_rgaa(Test441(), context_factory(html))

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1
    assert result.findings[0].evidence["adjacent_links_or_buttons"] == 1


def test_criterion_44_tests_are_registered_in_official_order():
    """Verify that criterion 44 tests are registered in official order for criterion 4.4."""
    test_ids = [test.test_id for test in build_default_registry().get_all() if test.criterion_id == "4.4"]

    assert test_ids == ["4.4.1"]


def test_finding_indicates_media_line_and_snippet(context_factory, run_rgaa):
    """Verify the finding indicates media line and snippet scenario for criterion 4.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<p>Film</p>\n<video src='v.mp4'><track kind='captions' src='fr.vtt'></video>"

    result = run_rgaa(Test441(), context_factory(html))

    assert result.status == Status.NEEDS_REVIEW
    assert result.findings[0].line == 2
    assert result.findings[0].snippet == '<video src="v.mp4"><track kind="captions" src="fr.vtt"></video>'
