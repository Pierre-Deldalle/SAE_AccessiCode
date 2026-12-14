"""Critères RGAA 13.7 et 13.8 : flashs, contenus en mouvement et clignotants."""

import asyncio

import pytest

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_13_consultation.criterion_13_7 import Test1371, Test1372, Test1373
from accessi_code.rgaa.tests.theme_13_consultation.criterion_13_8 import Test1381, Test1382

ANIMATED_GIF = b"GIF89a" + b"\x00" * 10 + b"\x21\xf9\x04" + b"\x00" * 10 + b"\x21\xf9\x04" + b"\x00;"
STATIC_GIF = b"GIF89a" + b"\x00" * 10 + b"\x21\xf9\x04" + b"\x00;"


def _styled(css: str, body: str = '<p class="x">Promo</p>') -> str:
    """Provide the styled fixture or helper used by this scenario.

    Args:
        css: Scenario value for CSS.
        body: Scenario value for body.

    Returns:
        The result or test double prepared for the scenario.
    """
    return f"<html><head><style>{css}</style></head><body>{body}</body></html>"


BLINK = "@keyframes blink { 50% { opacity: 0 } }"
SPIN = "@keyframes spin { to { transform: rotate(360deg) } }"


# 13.7.1 ---------------------------------------------------------------------


def test_1371_static_page_is_not_applicable(context_factory, run_rgaa):
    """Verify that static page is not applicable for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    context = context_factory('<img src="logo.gif" alt="">', resources={"logo.gif": STATIC_GIF})
    assert run_rgaa(Test1371(), context).status == Status.NOT_APPLICABLE


def test_1371_video_and_animated_image_need_review(context_factory, run_rgaa):
    """Verify the video and animated image need review scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<video src="v.mp4"></video><img src="anim.gif" alt="">'
    result = run_rgaa(Test1371(), context_factory(html, resources={"anim.gif": ANIMATED_GIF}))
    assert result.status == Status.NEEDS_REVIEW
    assert [finding.evidence["kind"] for finding in result.findings] == ["vidéo", "image animée"]


def test_1371_small_media_passes(context_factory, run_rgaa):
    """Verify that small media passes for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<img src="anim.gif" width="100" height="100" alt="">'
    assert run_rgaa(Test1371(), context_factory(html, resources={"anim.gif": ANIMATED_GIF})).status == Status.PASS


def test_1371_svg_animation_of_opacity(context_factory, run_rgaa):
    """Verify the SVG animation of opacity scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<svg><rect><animate attributeName="opacity" values="0;1" dur="0.1s"/></rect></svg>'
    assert run_rgaa(Test1371(), context_factory(html)).status == Status.NEEDS_REVIEW


# 13.7.2 ---------------------------------------------------------------------


def test_1372_fast_light_toggle_needs_review(context_factory, run_rgaa):
    """Verify the fast light toggle needs review scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<script>setInterval(() => { el.classList.toggle('on') }, 100);</script>"
    result = run_rgaa(Test1372(), context_factory(html))
    assert result.status == Status.NEEDS_REVIEW
    assert result.findings[0].evidence["delay_ms"] == 100


def test_1372_slow_toggle_passes_and_other_timers_are_ignored(context_factory, run_rgaa):
    """Verify that slow toggle passes and other timers are ignored for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    slow = "<script>setInterval(() => { el.style.opacity = o; }, 500);</script>"
    assert run_rgaa(Test1372(), context_factory(slow)).status == Status.PASS
    other = "<script>setInterval(() => { count++ }, 50); setTimeout(() => { el.hidden = true }, 50);</script>"
    assert run_rgaa(Test1372(), context_factory(other)).status == Status.NOT_APPLICABLE


# 13.7.3 ---------------------------------------------------------------------


def test_1373_fast_blink_needs_review(context_factory, run_rgaa):
    """Verify the fast blink needs review scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    result = run_rgaa(Test1373(), context_factory(_styled(f".x {{ animation: blink .1s infinite }} {BLINK}")))
    assert result.status == Status.NEEDS_REVIEW
    assert result.findings[0].evidence["frequency"] == 10


@pytest.mark.parametrize(
    "css",
    [
        f".x {{ animation: blink 1s infinite }} {BLINK}",
        f".x {{ animation: blink .1s infinite; width: 50px; height: 50px }} {BLINK}",
    ],
)
def test_1373_slow_or_small_blink_passes(css, context_factory, run_rgaa):
    """Verify that slow or small blink passes for criterion 13.7.

    Args:
        css: Scenario value for CSS.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = _styled(css, '<p class="x" style="width:50px;height:50px">Promo</p>')
    assert run_rgaa(Test1373(), context_factory(html)).status == Status.PASS


def test_1373_restart_of_the_cycle_counts_as_a_change(context_factory, run_rgaa):
    """Verify that restart of the cycle counts as a change for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    css = ".x { animation: ms 200ms infinite } @keyframes ms { 0% { opacity: 1 } 100% { opacity: 0 } }"
    result = run_rgaa(Test1373(), context_factory(_styled(css)))
    assert result.status == Status.NEEDS_REVIEW
    assert result.findings[0].evidence["frequency"] == 5


def test_1373_area_declared_in_the_rule_is_used(context_factory, run_rgaa):
    """Verify that area declared in the rule is used for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    css = f".x {{ animation: blink .1s infinite; width: 200px; height: 100px }} {BLINK}"
    assert run_rgaa(Test1373(), context_factory(_styled(css))).status == Status.PASS
    big = f".x {{ animation: blink .1s infinite; width: 400px; height: 100px }} {BLINK}"
    assert run_rgaa(Test1373(), context_factory(_styled(big))).status == Status.NEEDS_REVIEW


@pytest.mark.parametrize(
    "css",
    [
        f".x {{ animation: spin .1s infinite }} {SPIN}",
        ".x { animation: fade .3s } @keyframes fade { from { opacity: 0 } to { opacity: 1 } }",
        f".x:hover {{ animation: blink .1s infinite }} {BLINK}",
        f".absent {{ animation: blink .1s infinite }} {BLINK}",
    ],
)
def test_1373_non_flashing_animations_are_ignored(css, context_factory, run_rgaa):
    """Verify that non flashing animations are ignored for criterion 13.7.

    Args:
        css: Scenario value for CSS.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1373(), context_factory(_styled(css))).status == Status.NOT_APPLICABLE


# 13.8.1 ---------------------------------------------------------------------


def test_1381_nothing_moving_is_not_applicable(context_factory, run_rgaa):
    """Verify that nothing moving is not applicable for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1381(), context_factory("<p>Texte</p>")).status == Status.NOT_APPLICABLE


def test_1381_marquee(context_factory, run_rgaa):
    """Verify the marquee scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    result = run_rgaa(Test1381(), context_factory("<marquee>Défilant</marquee>"))
    assert result.status == Status.FAIL
    with_control = "<marquee>Défilant</marquee><button>Mettre en pause</button>"
    result = run_rgaa(Test1381(), context_factory(with_control))
    assert result.status == Status.NEEDS_REVIEW
    assert result.findings[0].evidence["pause_controls"] == ["Mettre en pause"]


def test_1381_autoplay_videos(context_factory, run_rgaa):
    """Verify the autoplay videos scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test1381(), context_factory("<video autoplay controls></video>")).status == Status.PASS
    assert run_rgaa(Test1381(), context_factory("<video autoplay muted loop></video>")).status == Status.FAIL
    assert run_rgaa(Test1381(), context_factory("<video autoplay muted></video>")).status == Status.NEEDS_REVIEW
    assert run_rgaa(Test1381(), context_factory("<video src='v.mp4'></video>")).status == Status.NOT_APPLICABLE


def test_1381_css_motion(context_factory, run_rgaa):
    """Verify the CSS motion scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    short = _styled(f".x {{ animation: spin 1s 3 }} {SPIN}")
    assert run_rgaa(Test1381(), context_factory(short)).status == Status.PASS
    endless = _styled(f".x {{ animation: spin 1s linear infinite }} {SPIN}")
    result = run_rgaa(Test1381(), context_factory(endless))
    assert result.status == Status.NEEDS_REVIEW
    assert "chargement" in result.findings[0].message


def test_1381_script_carousel_needs_review(context_factory, run_rgaa):
    """Verify the script carousel needs review scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<script>setInterval(function () { showSlide(i++) }, 5000);</script>"
    assert run_rgaa(Test1381(), context_factory(html)).status == Status.NEEDS_REVIEW


# 13.8.2 ---------------------------------------------------------------------


def test_1382_blinking(context_factory, run_rgaa):
    """Verify the blinking scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    endless = _styled(f".x {{ animation: blink 1s infinite }} {BLINK}")
    assert run_rgaa(Test1382(), context_factory(endless)).status == Status.NEEDS_REVIEW
    short = _styled(f".x {{ animation: blink 1s 3 }} {BLINK}")
    assert run_rgaa(Test1382(), context_factory(short)).status == Status.PASS
    fade = _styled(".x { animation: fade 10s } @keyframes fade { from { opacity: 0 } to { opacity: 1 } }")
    assert run_rgaa(Test1382(), context_factory(fade)).status == Status.NOT_APPLICABLE


def test_1382_script_blink_needs_review(context_factory, run_rgaa):
    """Verify the script blink needs review scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<script>setInterval(() => { el.style.visibility = v ? 'hidden' : 'visible' }, 500);</script>"
    assert run_rgaa(Test1382(), context_factory(html)).status == Status.NEEDS_REVIEW


# Emplacement des observations (13.7 et 13.8.2 n'ont pas de FAIL automatique) -----


def test_1371_review_is_located_on_the_media(context_factory, run_rgaa):
    """Verify that review is located on the media for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    finding = run_rgaa(Test1371(), context_factory('<p>Vidéo</p>\n<video src="v.mp4"></video>')).findings[0]
    assert (finding.line, finding.snippet) == (2, '<video src="v.mp4"></video>')


def test_1372_review_in_script_file_is_located_in_that_file(context_factory, run_rgaa):
    """Verify that review in script file is located in that file for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    code = "// Alerte\nsetInterval(() => {\n  el.classList.toggle('on')\n}, 100);\n"
    context = context_factory('<script src="alerte.js"></script>', resources={"alerte.js": code})
    finding = run_rgaa(Test1372(), context).findings[0]
    assert (finding.file, finding.line, finding.snippet) == ("alerte.js", 2, "setInterval(() => {")


def test_1373_review_is_located_on_the_css_rule(context_factory, run_rgaa, tmp_path):
    """Verify that review is located on the CSS rule for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
        tmp_path: Per-test temporary directory for input and output files.
    """
    context = context_factory(_styled(BLINK, '<p class="x">Promo</p>'))
    context.css_sources[tmp_path / "flash.css"] = "/* flash */\n\n.x {\n  animation: blink 0.1s infinite;\n}\n"
    finding = run_rgaa(Test1373(), context).findings[0]
    assert (finding.file, finding.line, finding.snippet) == ("flash.css", 3, ".x {")


def test_1381_marquee_failure_is_located_on_the_marquee(context_factory, run_rgaa):
    """Verify that marquee failure is located on the marquee for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    result = run_rgaa(Test1381(), context_factory("<h1>Infos</h1>\n<marquee>Promo</marquee>"))
    assert result.status == Status.FAIL
    assert (result.findings[0].line, result.findings[0].snippet) == (2, "<marquee>Promo</marquee>")


def test_1381_video_failure_is_located_on_the_video(context_factory, run_rgaa):
    """Verify that video failure is located on the video for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    result = run_rgaa(Test1381(), context_factory('<p>x</p>\n\n<video src="v.mp4" autoplay loop></video>'))
    assert result.status == Status.FAIL
    assert result.findings[0].line == 3
    assert result.findings[0].snippet == '<video src="v.mp4" autoplay="" loop=""></video>'


def test_1382_review_in_style_tag_is_located_in_the_page(context_factory, run_rgaa):
    """Verify that review in style tag is located in the page for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = f"<html><head>\n<style>\n{BLINK}\n.x {{ animation: blink 1s infinite }}\n</style></head>"
    html += '<body><p class="x">Promo</p></body></html>'
    finding = run_rgaa(Test1382(), context_factory(html)).findings[0]
    assert (finding.file, finding.line, finding.snippet) == (None, 4, ".x { animation: blink 1s infinite }")


# Exemples de correction --------------------------------------------------------


def test_1372_example_slows_the_real_timer(context_factory, run_rgaa):
    """Verify the example slows the real timer scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = "<script>setInterval(() => { el.classList.toggle('on') }, 100);</script>"
    finding = run_rgaa(Test1372(), context_factory(html)).findings[0]
    assert finding.recommendation.endswith(
        "Exemple si l'effet doit être ralenti : setInterval(…, 100) → setInterval(…, 167)"
    )


@pytest.mark.parametrize(
    ("animation", "expected"),
    [
        # Un flash par cycle : 0.1 s → 0.4 s (2,5 flashs par seconde).
        ("blink 0.1s infinite", "dans la règle .x, animation-duration: 0.1s → animation-duration: 0.4s"),
        # Durée exactement au seuil de 3 par seconde : on passe au dixième supérieur.
        ("blink 0.2s infinite", "dans la règle .x, animation-duration: 0.2s → animation-duration: 0.4s"),
    ],
)
def test_1373_example_slows_the_real_animation(animation, expected, context_factory, run_rgaa):
    """Verify the example slows the real animation scenario for criterion 13.7.

    Args:
        animation: Scenario value for animation.
        expected: Expected output or verdict for this scenario.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    finding = run_rgaa(Test1373(), context_factory(_styled(f"{BLINK} .x {{ animation: {animation} }}"))).findings[0]
    assert finding.recommendation.endswith(expected)


def test_1381_marquee_example_keeps_the_real_text(context_factory, run_rgaa):
    """Verify that marquee example keeps the real text for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    finding = run_rgaa(Test1381(), context_factory('<marquee class="info">Soldes &amp; promos</marquee>')).findings[0]
    assert finding.recommendation.endswith(
        'Exemple : <marquee class="info">Soldes &amp; promos</marquee> → <p>Soldes &amp; promos</p>'
    )


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        # FAIL : lecture automatique en boucle, aucun bouton.
        (
            '<video src="v.mp4" autoplay loop></video>',
            'Exemple : <video src="v.mp4" autoplay="" loop=""> → <video src="v.mp4" autoplay="" loop="" controls="">',
        ),
        # NEEDS_REVIEW : un bouton existe, mais la vidéo n'a pas de contrôles.
        (
            '<video src="v.mp4" autoplay></video><button>Pause</button>',
            'Exemple : <video src="v.mp4" autoplay=""> → <video src="v.mp4" autoplay="" controls="">',
        ),
    ],
)
def test_1381_video_example_adds_controls(html, expected, context_factory, run_rgaa):
    """Verify the video example adds controls scenario for criterion 13.7.

    Args:
        html: HTML input for this scenario.
        expected: Expected output or verdict for this scenario.
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    finding = run_rgaa(Test1381(), context_factory(html)).findings[0]
    assert finding.recommendation.endswith(expected)


def test_138_css_example_limits_repetitions_to_five_seconds(context_factory, run_rgaa):
    """Verify the CSS example limits repetitions to five seconds scenario for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = _styled(f"{SPIN} .x {{ animation: spin 2s 1s infinite }}")
    finding = run_rgaa(Test1381(), context_factory(html)).findings[0]
    assert finding.recommendation.endswith(
        "Exemple pour limiter l'animation à 5 secondes : dans la règle .x, "
        "animation-iteration-count: infinite → animation-iteration-count: 2"
    )


def test_138_no_iteration_example_when_one_cycle_is_too_long(context_factory, run_rgaa):
    """Verify that no iteration example when one cycle is too long for criterion 13.7.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    finding = run_rgaa(Test1382(), context_factory(_styled(f"{BLINK} .x {{ animation: blink 6s infinite }}")))
    assert "Exemple" not in finding.findings[0].recommendation


@pytest.mark.parametrize("test", [Test1371(), Test1372(), Test1373(), Test1381(), Test1382()])
def test_13_7_missing_dom_raises_error(test, context_factory):
    """Verify that 7 missing DOM raises error for criterion 13.7.

    Args:
        test: Check instance exercised by the scenario.
        context_factory: Fixture that builds an audit context from the scenario HTML.
    """
    context = context_factory("<p>x</p>")
    context.dom = None
    with pytest.raises(ValueError, match="nécessite un DOM"):
        asyncio.run(test.run(context))
