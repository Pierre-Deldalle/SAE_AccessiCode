"""Critère RGAA 1.4 : alternative des CAPTCHA et images-tests."""

import pytest

from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_01_images.criterion_1_4 import (
    Test141,
    Test142,
    Test143,
    Test144,
    Test145,
    Test146,
    Test147,
)
from tests.unit.rgaa.theme_01_images.image_fakes import alternative, profile, services

ALL = [Test141, Test142, Test143, Test144, Test145, Test146, Test147]
CAPTCHA = '<img id="captcha" src="captcha.png" alt="Code de sécurité à recopier">'


@pytest.mark.parametrize("cls", ALL)
def test_no_element_is_not_applicable(cls, context_factory, run_rgaa):
    """Verify the no matching element makes this check not applicable scenario for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(cls(), context_factory("<p>Texte</p>"), services()).status == Status.NOT_APPLICABLE


def test_141_relevant_captcha_alternative_passes(context_factory, run_rgaa):
    """Verify that relevant captcha alternative passes for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = services(alternative_analysis=alternative(relevant=True))
    assert run_rgaa(Test141(), context_factory(CAPTCHA), ai).status == Status.PASS
    assert ai.image_analyzer.analyze_alternative.await_args.kwargs["mode"] == "captcha"


def test_141_irrelevant_captcha_alternative_fails(context_factory, run_rgaa):
    """Verify that irrelevant captcha alternative fails for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = services(alternative_analysis=alternative(relevant=False, suggestion="Code de sécurité à recopier"))
    result = run_rgaa(Test141(), context_factory(f"<p>Vérification</p>\n{CAPTCHA}"), ai)
    assert result.status == Status.FAIL
    assert "Proposition : « Code de sécurité à recopier »." in result.findings[0].recommendation
    assert result.findings[0].line == 2
    assert result.findings[0].snippet == '<img id="captcha" src="captcha.png" alt="Code de sécurité à recopier">'


def test_141_low_confidence_needs_review(context_factory, run_rgaa):
    """Verify that a low-confidence model response requires manual review for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = services(alternative_analysis=alternative(relevant=True, confidence="low"))
    assert run_rgaa(Test141(), context_factory(CAPTCHA), ai).status == Status.NEEDS_REVIEW


def test_141_without_ai_needs_review(context_factory, run_rgaa):
    """Verify that the absence of an AI service requires manual review for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    assert run_rgaa(Test141(), context_factory(CAPTCHA)).status == Status.NEEDS_REVIEW


def test_141_ai_exception_gives_error(context_factory, run_rgaa):
    """Verify that an exception from the AI service yields an execution error for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = services(alternative_analysis=RuntimeError("panne"))
    assert run_rgaa(Test141(), context_factory(CAPTCHA), ai).status == Status.ERROR


def test_141_captcha_detected_by_ai_profile(context_factory, run_rgaa):
    """Verify the captcha detected by AI profile scenario for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = services(image_profile=profile(captcha=True), alternative_analysis=alternative(relevant=False))
    assert run_rgaa(Test141(), context_factory('<img src="x.png" alt="x7Kp2">'), ai).status == Status.FAIL


def test_141_ordinary_image_is_not_applicable(context_factory, run_rgaa):
    """Verify that ordinary image is not applicable for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    ai = services(image_profile=profile(captcha=False))
    assert run_rgaa(Test141(), context_factory('<img src="x.png" alt="Logo">'), ai).status == Status.NOT_APPLICABLE
    ai.image_analyzer.analyze_alternative.assert_not_called()


def test_141_captcha_without_alternative_is_out_of_scope(context_factory, run_rgaa):
    """Verify that captcha without alternative is out of scope for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<img class="captcha" src="c.png">'
    assert run_rgaa(Test141(), context_factory(html), services()).status == Status.NOT_APPLICABLE


def test_143_captcha_image_button(context_factory, run_rgaa):
    """Verify the captcha image button scenario for criterion 1.4.

    Args:
        context_factory: Fixture that builds an audit context from the scenario HTML.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    html = '<input type="image" class="captcha" src="c.png" alt="Valider le code de sécurité">'
    assert run_rgaa(Test143(), context_factory(html), services()).status == Status.PASS
