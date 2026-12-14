import pytest

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.default_registry import build_default_registry
from accessi_code.rgaa.tests.theme_04_multimedia.criterion_4_5 import (
    Test451,
    Test452,
)


@pytest.mark.parametrize("test_class", [Test451, Test452])
def test_criterion_45_without_video_is_not_applicable(
    test_class,
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 without video is not applicable for criterion 4.5.

    Args:
        test_class: RGAA check class exercised by this scenario.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<audio src="speech.mp3"></audio>'

    result = run_rgaa(
        test_class(),
        context_factory(html),
    )

    assert result.status == Status.NOT_APPLICABLE
    assert result.tested_elements == 0


@pytest.mark.parametrize("test_class", [Test451, Test452])
def test_criterion_45_video_requires_manual_review(
    test_class,
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 video requires manual review for criterion 4.5.

    Args:
        test_class: RGAA check class exercised by this scenario.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<video id="lecture" src="lecture.mp4"><track kind="descriptions" src="lecture-description.vtt"></video>'

    result = run_rgaa(
        test_class(),
        context_factory(html),
    )

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1

    assert result.findings[0].element == "video#lecture"

    assert result.findings[0].evidence["description_tracks_count"] == 1

    assert result.findings[0].evidence["track_sources"] == ["lecture-description.vtt"]

    assert result.findings[0].evidence["media_type_requires_review"] is True


@pytest.mark.parametrize("test_class", [Test451, Test452])
def test_criterion_45_video_without_description_requires_review(
    test_class,
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 video without description requires review for criterion 4.5.

    Args:
        test_class: RGAA check class exercised by this scenario.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<video id="lecture" src="lecture.mp4"></video>'

    result = run_rgaa(
        test_class(),
        context_factory(html),
    )

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1

    assert result.findings[0].element == "video#lecture"

    assert result.findings[0].evidence["description_tracks_count"] == 0

    assert result.findings[0].evidence["track_sources"] == []

    assert result.findings[0].evidence["adjacent_audio_description_alternatives"] == 0

    assert result.findings[0].evidence["media_type_requires_review"] is True


def test_criterion_45_detects_adjacent_audio_description_alternative(
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 detects adjacent audio description alternative for criterion 4.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = (
        "<div>"
        '<video src="lecture.mp4"></video>'
        '<a href="lecture-audiodescription.mp4">'
        "Version avec audiodescription"
        "</a>"
        "</div>"
    )

    result = run_rgaa(
        Test452(),
        context_factory(html),
    )

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1

    assert result.findings[0].evidence["adjacent_audio_description_alternatives"] == 1


@pytest.mark.parametrize(
    "alternative",
    [
        '<a href="description.mp4">Audiodescription</a>',
        ('<a href="description.mp4" aria-label="Audiodescription">Version</a>'),
        ('<button title="Audio description">Version</button>'),
        '<a href="description.mp4">Version audio</a>',
        '<a href="description.mp4">Description audio</a>',
    ],
)
def test_criterion_45_detects_audio_description_variants(
    alternative,
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 detects audio description variants for criterion 4.5.

    Args:
        alternative: Scenario value for alternative.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = f'<div><video src="lecture.mp4"></video>{alternative}</div>'

    result = run_rgaa(
        Test452(),
        context_factory(html),
    )

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1

    assert result.findings[0].evidence["adjacent_audio_description_alternatives"] == 1


@pytest.mark.parametrize(
    "link_text",
    [
        "Transcription",
        "Sous-titres",
        "Version texte",
        "Télécharger la vidéo",
        "Vidéo alternative",
    ],
)
def test_criterion_45_ignores_unrelated_adjacent_links(
    link_text,
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 ignores unrelated adjacent links for criterion 4.5.

    Args:
        link_text: Scenario value for link text.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = f'<div><video src="lecture.mp4"></video><a href="alternative.html">{link_text}</a></div>'

    result = run_rgaa(
        Test452(),
        context_factory(html),
    )

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1

    assert result.findings[0].evidence["adjacent_audio_description_alternatives"] == 0


def test_criterion_45_ignores_decorative_video(
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 ignores decorative video for criterion 4.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<video aria-hidden="true" src="decorative.mp4"></video>'

    result = run_rgaa(
        Test451(),
        context_factory(html),
    )

    assert result.status == Status.NOT_APPLICABLE
    assert result.tested_elements == 0


def test_criterion_45_ignores_presentation_video(
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 ignores presentation video for criterion 4.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<video role="presentation" src="decorative.mp4"></video>'

    result = run_rgaa(
        Test451(),
        context_factory(html),
    )

    assert result.status == Status.NOT_APPLICABLE
    assert result.tested_elements == 0


def test_criterion_45_multiple_videos_are_all_tested(
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 multiple videos are all tested for criterion 4.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = """
        <div>
            <video id="video-1" src="video-1.mp4">
                <track
                    kind="descriptions"
                    src="video-1-description.vtt"
                >
            </video>

            <video id="video-2" src="video-2.mp4"></video>

            <video
                id="video-3"
                aria-hidden="true"
                src="decorative.mp4"
            ></video>
        </div>
    """

    result = run_rgaa(
        Test451(),
        context_factory(html),
    )

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 2

    assert len(result.findings) == 2

    assert result.findings[0].element == "video#video-1"
    assert result.findings[1].element == "video#video-2"

    assert result.findings[0].evidence["description_tracks_count"] == 1

    assert result.findings[1].evidence["description_tracks_count"] == 0


def test_criterion_45_track_without_src_is_not_counted(
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 track without src is not counted for criterion 4.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = """
        <video id="lecture" src="lecture.mp4">
            <track kind="descriptions">
        </video>
    """

    result = run_rgaa(
        Test451(),
        context_factory(html),
    )

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1

    assert result.findings[0].evidence["description_tracks_count"] == 0

    assert result.findings[0].evidence["track_sources"] == []


def test_criterion_45_other_track_kind_is_not_counted(
    context_factory,
    run_rgaa,
):
    """Verify that criterion 45 other track kind is not counted for criterion 4.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = """
        <video id="lecture" src="lecture.mp4">
            <track
                kind="subtitles"
                src="lecture-subtitles.vtt"
            >
        </video>
    """

    result = run_rgaa(
        Test451(),
        context_factory(html),
    )

    assert result.status == Status.NEEDS_REVIEW
    assert result.tested_elements == 1

    assert result.findings[0].evidence["description_tracks_count"] == 0

    assert result.findings[0].evidence["track_sources"] == []


def test_criterion_45_tests_are_registered_in_official_order():
    """Verify that criterion 45 tests are registered in official order for criterion 4.5."""
    test_ids = [test.test_id for test in build_default_registry().get_all() if test.criterion_id == "4.5"]

    assert test_ids == ["4.5.1", "4.5.2"]


def test_finding_indicates_media_line_and_snippet(context_factory, run_rgaa):
    """Verify the finding indicates media line and snippet scenario for criterion 4.5.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<p>Film</p>\n<video src='v.mp4'></video>"

    result = run_rgaa(Test451(), context_factory(html))

    assert result.status == Status.NEEDS_REVIEW
    assert result.findings[0].line == 2
    assert result.findings[0].snippet == '<video src="v.mp4"></video>'
