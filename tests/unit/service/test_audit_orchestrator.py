"""Tests de la sélection des thématiques et de l'orchestration d'audit."""

from pathlib import Path

import pytest

from accessi_code.input.url_capture import CapturedPage, SiteCapture, SiteCaptureError
from accessi_code.models.result import Finding, TestStatus
from accessi_code.models.result import TestResult as Result
from accessi_code.rgaa.base import RGAATest
from accessi_code.rgaa.registry import TestRegistry as Registry
from accessi_code.rgaa.themes import (
    filter_registry_by_themes,
    implemented_themes,
    parse_theme_label,
    theme_number,
)
from accessi_code.service.audit_orchestrator import (
    AuditOrchestrator,
    AuditRequest,
    AuditRequestError,
)
from accessi_code.service.audit_services import AuditServices

# Contextes reçus par les tests factices, du plus ancien au plus récent.
CONTEXTS: list = []


def make_test(test_id: str, criterion_id: str, status=TestStatus.PASS, error: Exception | None = None):
    """Prepare the test used by the scenario.

    Args:
        test_id: Identifier of the check exercised by the scenario.
        criterion_id: Scenario value for criterion ID.
        status: Status supplied to or expected from the check.
        error: Exception used to exercise the failure path.

    Returns:
        The result or test double prepared for the scenario.
    """

    class FakeTest(RGAATest):
        """Model the test dependency used by these scenarios."""

        async def run(self, context, services=None):
            """Simulate check execution for the scenario.

            Args:
                context: Audit context prepared for this scenario.
                services: Audit services or test doubles available to the check.

            Returns:
                The result or test double prepared for the scenario.
            """
            CONTEXTS.append(context)
            if error is not None:
                raise error
            return Result(test_id=test_id, criterion_id=criterion_id, status=status, summary="ok")

    FakeTest.test_id = test_id
    FakeTest.criterion_id = criterion_id
    return FakeTest()


def registry_factory():
    """Provide the registry factory fixture or helper used by this scenario.

    Returns:
        The result or test double prepared for the scenario.
    """
    return Registry(
        [
            make_test("1.1.1", "1.1"),
            make_test("6.1.1", "6.1", TestStatus.NEEDS_REVIEW),
            make_test("6.2.1", "6.2", TestStatus.FAIL),
        ]
    )


@pytest.fixture
def html_file(tmp_path: Path) -> Path:
    """Provide the HTML file fixture or helper used by this scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.

    Returns:
        The result or test double prepared for the scenario.
    """
    path = tmp_path / "page.html"
    path.write_text("<!DOCTYPE html><html lang='fr'><body><p>Bonjour</p></body></html>", encoding="utf-8")
    return path


class FakeCapturer:
    """Capture factice : un petit site de deux pages, sans navigateur ni réseau."""

    def __init__(self) -> None:
        """Initialize the fake capturer test double with the supplied state."""
        self.site_calls: list[str] = []
        self.screenshot_calls: list[str] = []
        self.error: Exception | None = None

    @property
    def last_context(self):
        """Provide the last context fixture or helper used by this scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        return CONTEXTS[-1]

    async def site(self, url: str, destination: Path) -> SiteCapture:
        """Provide the site fixture or helper used by this scenario.

        Args:
            url: Scenario value for URL.
            destination: Scenario value for destination.

        Returns:
            The result or test double prepared for the scenario.
        """
        self.site_calls.append(url)
        if self.error is not None:
            raise self.error
        root = destination / "site"
        root.mkdir(parents=True)
        home = root / "index.html"
        home.write_text("<!DOCTYPE html><html lang='fr'><body><a href='a-propos.html'>À propos</a></body></html>")
        about = root / "a-propos.html"
        about.write_text("<!DOCTYPE html><html lang='fr'><body><a href='index.html'>Accueil</a></body></html>")
        shot = destination / "captures" / "page-entiere.png"
        shot.parent.mkdir()
        shot.write_bytes(b"png")
        return SiteCapture(
            url="https://exemple.fr/a-propos.html",
            root=root,
            main_page=about,
            pages=[
                CapturedPage("https://exemple.fr/a-propos.html", "a-propos.html"),
                CapturedPage("https://exemple.fr/", "index.html"),
            ],
            files=[home, about],
            screenshots=[shot],
            inventory_complete=False,
        )

    async def screenshots(self, url: str, destination: Path) -> list[Path]:
        """Provide the screenshots fixture or helper used by this scenario.

        Args:
            url: Scenario value for URL.
            destination: Scenario value for destination.

        Returns:
            The result or test double prepared for the scenario.
        """
        self.screenshot_calls.append(url)
        if self.error is not None:
            raise self.error
        destination.mkdir(parents=True, exist_ok=True)
        shot = destination / "premier-ecran.png"
        shot.write_bytes(b"png")
        return [shot]


@pytest.fixture
def capturer() -> FakeCapturer:
    """Provide the capturer fixture or helper used by this scenario.

    Returns:
        The result or test double prepared for the scenario.
    """
    CONTEXTS.clear()
    return FakeCapturer()


@pytest.fixture
def orchestrator(tmp_path: Path, capturer: FakeCapturer) -> AuditOrchestrator:
    """Provide the orchestrator fixture or helper used by this scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        capturer: Scenario value for capturer.

    Returns:
        The result or test double prepared for the scenario.
    """
    return AuditOrchestrator(
        workspace_root=tmp_path / "workspace",
        registry_factory=registry_factory,
        services_factory=AuditServices,
        url_capturer=capturer,
    )


# --- Catalogue des thématiques -------------------------------------------


def test_theme_number_from_criterion():
    """Verify the theme number from criterion scenario."""
    assert theme_number("6.1") == 6
    assert theme_number("11.1") == 11
    assert theme_number("14.1") is None
    assert theme_number("abc") is None


def test_parse_theme_label():
    """Verify the parse theme label scenario."""
    assert parse_theme_label("6. Liens") == 6
    assert parse_theme_label("13. Consultation") == 13
    assert parse_theme_label("Liens") is None


def test_filter_registry_keeps_only_selected_themes_in_order():
    """Verify that filter registry keeps only selected themes in order."""
    registry = registry_factory()
    filtered = filter_registry_by_themes(registry, {6})
    assert [t.test_id for t in filtered] == ["6.1.1", "6.2.1"]
    assert len(registry) == 3  # Le registre d'origine est intact.


def test_implemented_themes():
    """Verify the implemented themes scenario."""
    assert implemented_themes(registry_factory()) == {1, 6}


# --- Orchestrateur ----------------------------------------------------------


@pytest.mark.asyncio
async def test_runs_only_selected_themes(orchestrator, html_file):
    """Verify that runs only selected themes.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        html_file: HTML file supplied by the scenario fixture.
    """
    outcome = await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({6})))

    test_ids = [t.test_id for c in outcome.result.criteria for t in c.tests]
    assert test_ids == ["6.1.1", "6.2.1"]
    assert outcome.executed_themes == {6}
    assert outcome.implemented_themes == {1, 6}
    assert outcome.notices == []


@pytest.mark.asyncio
async def test_themes_without_tests_are_reported_not_audited(orchestrator, html_file):
    """Verify that themes without tests are reported not audited.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        html_file: HTML file supplied by the scenario fixture.
    """
    outcome = await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({1, 2})))

    assert outcome.executed_themes == {1}
    assert any("2. Cadres" in notice for notice in outcome.notices)


@pytest.mark.asyncio
async def test_no_implemented_theme_raises(orchestrator, html_file):
    """Verify that no implemented theme raises.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        html_file: HTML file supplied by the scenario fixture.
    """
    with pytest.raises(AuditRequestError, match="Aucun test automatisé"):
        await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({2, 3})))


@pytest.mark.asyncio
async def test_empty_selection_raises(orchestrator, html_file):
    """Verify that empty selection raises.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        html_file: HTML file supplied by the scenario fixture.
    """
    with pytest.raises(AuditRequestError, match="au moins une thématique"):
        await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset()))


@pytest.mark.asyncio
async def test_unknown_theme_raises(orchestrator, html_file):
    """Verify that unknown theme raises.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        html_file: HTML file supplied by the scenario fixture.
    """
    with pytest.raises(AuditRequestError, match="inconnues"):
        await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({42})))


@pytest.mark.asyncio
async def test_missing_html_raises(orchestrator, tmp_path):
    """Verify that missing HTML raises.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        tmp_path: Per-test temporary directory for input and output files.
    """
    css = tmp_path / "style.css"
    css.write_text("body{}", encoding="utf-8")
    with pytest.raises(AuditRequestError, match="fichier HTML"):
        await orchestrator.run(AuditRequest(files=(css,), themes=frozenset({1})))


@pytest.mark.asyncio
async def test_missing_file_raises(orchestrator, tmp_path):
    """Verify that missing file raises.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        tmp_path: Per-test temporary directory for input and output files.
    """
    with pytest.raises(AuditRequestError, match="introuvables"):
        await orchestrator.run(AuditRequest(files=(tmp_path / "absent.html",), themes=frozenset({1})))


@pytest.mark.asyncio
async def test_url_only_is_captured_then_audited(orchestrator, capturer):
    """Verify that URL only is captured then audited.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        capturer: Scenario value for capturer.
    """
    outcome = await orchestrator.run(AuditRequest(url="exemple.fr/a-propos.html", themes=frozenset({1})))

    assert capturer.site_calls == ["exemple.fr/a-propos.html"]
    assert [t.test_id for c in outcome.result.criteria for t in c.tests] == ["1.1.1"]
    context = capturer.last_context
    # Page saisie choisie comme page principale, même si index.html est aussi capturée.
    assert context.html_path.name == "a-propos.html"
    assert set(context.page_doms) == {"a-propos.html", "index.html"}
    assert context.source_url == "https://exemple.fr/a-propos.html"
    assert context.page_urls["index.html"] == "https://exemple.fr/"
    assert [path.name for path in context.screenshots] == ["page-entiere.png"]
    assert all(path.is_file() for path in context.screenshots)
    assert context.site_inventory_complete is False
    assert any("Page auditée : https://exemple.fr/a-propos.html" in notice for notice in outcome.notices)
    # Le dossier temporaire de capture est supprimé.
    assert not any((orchestrator.workspace_root / "telechargements").glob("*"))


@pytest.mark.asyncio
async def test_url_audit_findings_show_page_address(tmp_path, capturer):
    """Verify the URL audit findings show page address scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        capturer: Scenario value for capturer.
    """

    class FindingTest(RGAATest):
        """Simulate check 1.1.1 in tests of the audit machinery."""

        test_id = "1.1.1"
        criterion_id = "1.1"

        async def run(self, context, services=None):
            """Simulate check execution for the scenario.

            Args:
                context: Audit context prepared for this scenario.
                services: Audit services or test doubles available to the check.

            Returns:
                The result or test double prepared for the scenario.
            """
            findings = [
                Finding(element="img", message="a", file="index.html", line=3),
                Finding(element="img", message="b", file="fichiers-importes/notes.txt"),
            ]
            return Result(self.test_id, self.criterion_id, TestStatus.FAIL, "ko", findings=findings)

    orchestrator = AuditOrchestrator(
        workspace_root=tmp_path / "workspace",
        registry_factory=lambda: Registry([FindingTest()]),
        services_factory=AuditServices,
        url_capturer=capturer,
    )
    outcome = await orchestrator.run(AuditRequest(url="exemple.fr/a-propos.html", themes=frozenset({1})))

    findings = outcome.result.criteria[0].tests[0].findings
    assert [(f.file, f.line) for f in findings] == [
        ("https://exemple.fr/", 3),
        ("fichiers-importes/notes.txt", None),
    ]


@pytest.mark.asyncio
async def test_url_capture_error_is_shown_to_user(orchestrator, capturer):
    """Verify that URL capture error is shown to user.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        capturer: Scenario value for capturer.
    """
    capturer.error = SiteCaptureError("Adresse introuvable : vérifiez le lien saisi.")
    with pytest.raises(AuditRequestError, match="Adresse introuvable"):
        await orchestrator.run(AuditRequest(url="https://inconnu.invalid", themes=frozenset({1})))


@pytest.mark.asyncio
async def test_invalid_url_is_refused_before_capture(orchestrator, capturer):
    """Verify that invalid URL is refused before capture.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        capturer: Scenario value for capturer.
    """
    with pytest.raises(AuditRequestError, match="http"):
        await orchestrator.run(AuditRequest(url="ftp://exemple.fr", themes=frozenset({1})))
    assert capturer.site_calls == []


@pytest.mark.asyncio
async def test_nothing_to_audit_raises(orchestrator):
    """Verify that nothing to audit raises.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
    """
    with pytest.raises(AuditRequestError, match="lien"):
        await orchestrator.run(AuditRequest(themes=frozenset({1})))


@pytest.mark.asyncio
async def test_url_without_capturer_is_refused(tmp_path):
    """Verify that URL without capturer is refused.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    orchestrator = AuditOrchestrator(
        workspace_root=tmp_path / "workspace",
        registry_factory=registry_factory,
        services_factory=AuditServices,
        url_capturer=None,
    )
    with pytest.raises(AuditRequestError, match="lien n'est pas disponible"):
        await orchestrator.run(AuditRequest(url="https://exemple.fr", themes=frozenset({1})))


@pytest.mark.asyncio
async def test_files_are_audited_first_and_url_gives_screenshots(orchestrator, capturer, html_file):
    """Verify that files are audited first and URL gives screenshots.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        capturer: Scenario value for capturer.
        html_file: HTML file supplied by the scenario fixture.
    """
    outcome = await orchestrator.run(AuditRequest(files=(html_file,), url="https://exemple.fr", themes=frozenset({1})))

    assert capturer.site_calls == []
    assert capturer.screenshot_calls == ["https://exemple.fr"]
    context = capturer.last_context
    assert context.html_path.name == "page.html"
    assert [path.name for path in context.screenshots] == ["premier-ecran.png"]
    assert any("captures d'écran" in notice for notice in outcome.notices)


@pytest.mark.asyncio
async def test_screenshot_failure_does_not_stop_file_audit(orchestrator, capturer, html_file):
    """Verify that screenshot failure does not stop file audit.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        capturer: Scenario value for capturer.
        html_file: HTML file supplied by the scenario fixture.
    """
    capturer.error = SiteCaptureError("Le site ne répond pas.")
    outcome = await orchestrator.run(AuditRequest(files=(html_file,), url="https://exemple.fr", themes=frozenset({1})))

    assert outcome.result.criteria
    assert any("Le site ne répond pas." in notice for notice in outcome.notices)


@pytest.mark.asyncio
async def test_several_html_files_notice(orchestrator, html_file, tmp_path):
    """Verify the several HTML files notice scenario.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        html_file: HTML file supplied by the scenario fixture.
        tmp_path: Per-test temporary directory for input and output files.
    """
    second = tmp_path / "autre.html"
    second.write_text("<html></html>", encoding="utf-8")
    outcome = await orchestrator.run(AuditRequest(files=(html_file, second), themes=frozenset({1})))
    assert any("page principale analysée" in notice for notice in outcome.notices)


@pytest.mark.asyncio
async def test_failing_test_becomes_error_without_stopping_audit(tmp_path, html_file):
    """Verify the failing test becomes error without stopping audit scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        html_file: HTML file supplied by the scenario fixture.
    """

    def factory():
        """Provide the factory fixture or helper used by this scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        return Registry([make_test("1.1.1", "1.1", error=RuntimeError("boom")), make_test("1.7.1", "1.7")])

    orchestrator = AuditOrchestrator(workspace_root=tmp_path / "ws", registry_factory=factory, services_factory=None)
    outcome = await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({1})))

    statuses = {t.test_id: t.status for c in outcome.result.criteria for t in c.tests}
    assert statuses == {"1.1.1": TestStatus.ERROR, "1.7.1": TestStatus.PASS}


@pytest.mark.asyncio
async def test_unavailable_ai_services_fall_back_with_notice(tmp_path, html_file):
    """Verify the unavailable AI services fall back with notice scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        html_file: HTML file supplied by the scenario fixture.
    """

    def broken_services():
        """Provide the broken services fixture or helper used by this scenario."""
        raise RuntimeError("OLLAMA_HOST manquant")

    orchestrator = AuditOrchestrator(
        workspace_root=tmp_path / "ws",
        registry_factory=registry_factory,
        services_factory=broken_services,
    )
    outcome = await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({1})))

    assert any("Services IA indisponibles" in notice for notice in outcome.notices)
    assert outcome.result.criteria  # L'audit déterministe a bien eu lieu.


# Analyse du rendu (Playwright) et durées mesurées


class FakeEnricher:
    """Remplace le ContextEnricher : aucun navigateur n'est lancé."""

    def __init__(self, error: str | None = None, raises: Exception | None = None):
        """Initialize the fake enricher test double with the supplied state.

        Args:
            error: Exception used to exercise the failure path.
            raises: Scenario value for raises.
        """
        self.calls = 0
        self.error = error
        self.raises = raises

    async def enrich(self, context):
        """Simulate context enrichment for the scenario.

        Args:
            context: Audit context prepared for this scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        self.calls += 1
        if self.raises is not None:
            raise self.raises

        class Report:
            """Model the report dependency used by these scenarios."""

            error = self.error
            non_text_error = None

        return Report()


def make_rendering_test(test_id: str, criterion_id: str):
    """Test qui exploite les styles calculés, comme les critères de contraste."""
    from accessi_code.models.capabilities import Capability

    test = make_test(test_id, criterion_id)
    type(test).optional_capabilities = frozenset({Capability.TEXT_CONTRAST})
    return test


def rendering_registry():
    """Provide the rendering registry fixture or helper used by this scenario.

    Returns:
        The result or test double prepared for the scenario.
    """
    return Registry([make_test("1.1.1", "1.1"), make_rendering_test("3.2.1", "3.2")])


def make_orchestrator(tmp_path: Path, enricher: FakeEnricher | None) -> AuditOrchestrator:
    """Prepare the orchestrator used by the scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        enricher: Scenario value for enricher.

    Returns:
        The result or test double prepared for the scenario.
    """
    return AuditOrchestrator(
        workspace_root=tmp_path / "workspace",
        registry_factory=rendering_registry,
        services_factory=None,
        enricher_factory=(lambda: enricher) if enricher is not None else None,
    )


@pytest.mark.asyncio
async def test_rendering_runs_only_for_themes_that_need_it(tmp_path, html_file):
    """Verify that rendering runs only for themes that need it.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        html_file: HTML file supplied by the scenario fixture.
    """
    enricher = FakeEnricher()
    orchestrator = make_orchestrator(tmp_path, enricher)

    await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({1})))
    assert enricher.calls == 0

    await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({3})))
    assert enricher.calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "enricher",
    [FakeEnricher(error="Chromium introuvable"), FakeEnricher(raises=RuntimeError("navigateur absent"))],
)
async def test_rendering_failure_is_reported_without_stopping_audit(tmp_path, html_file, enricher):
    """Verify that rendering failure is reported without stopping audit.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        html_file: HTML file supplied by the scenario fixture.
        enricher: Scenario value for enricher.
    """
    orchestrator = make_orchestrator(tmp_path, enricher)

    outcome = await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({3})))

    assert any("analyse du rendu" in notice.lower() for notice in outcome.notices)
    assert {t.test_id for c in outcome.result.criteria for t in c.tests} == {"3.2.1"}


@pytest.mark.asyncio
async def test_durations_are_saved_and_used_by_the_next_estimate(tmp_path, html_file):
    """Verify that durations are saved and used by the next estimate.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        html_file: HTML file supplied by the scenario fixture.
    """
    orchestrator = make_orchestrator(tmp_path, FakeEnricher())
    assert orchestrator.estimate(frozenset({1, 3})).measured_tests == 0

    await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({1, 3})))

    reopened = make_orchestrator(tmp_path, FakeEnricher())
    estimate = reopened.estimate(frozenset({1, 3}))
    assert estimate.fully_measured
    assert estimate.with_enrichment
    assert (tmp_path / "workspace" / "audit_timings.json").is_file()


def test_estimate_without_tests_is_none(tmp_path):
    """Verify that estimate without tests is None.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    orchestrator = make_orchestrator(tmp_path, None)

    assert orchestrator.estimate(frozenset({13})) is None
    assert orchestrator.estimate(frozenset({3})).with_enrichment is False


@pytest.mark.asyncio
async def test_homepage_is_the_main_page(tmp_path, orchestrator):
    """Verify that homepage is the main page.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        orchestrator: Audit orchestrator supplied by the fixture.
    """
    other = tmp_path / "a-propos.html"
    other.write_text("<html lang='fr'><body>A</body></html>", encoding="utf-8")
    home = tmp_path / "index.html"
    home.write_text("<html lang='fr'><body>Accueil</body></html>", encoding="utf-8")

    outcome = await orchestrator.run(AuditRequest(files=(other, home), themes=frozenset({1})))

    assert any("page principale analysée est index.html" in notice for notice in outcome.notices)


# Vérification du serveur d'IA


def make_ai_orchestrator(tmp_path: Path, *, ai_ok: bool, calls: list[str]) -> AuditOrchestrator:
    """Prepare the AI orchestrator used by the scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        ai_ok: Scenario value for AI ok.
        calls: Scenario value for calls.

    Returns:
        The result or test double prepared for the scenario.
    """

    async def ai_check():
        """Provide the AI check fixture or helper used by this scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        calls.append("check")
        return ai_ok

    def services_factory():
        """Provide the services factory fixture or helper used by this scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        calls.append("services")
        return AuditServices()

    return AuditOrchestrator(
        workspace_root=tmp_path / "workspace",
        registry_factory=registry_factory,
        services_factory=services_factory,
        enricher_factory=None,
        ai_check=ai_check,
    )


@pytest.mark.asyncio
async def test_unavailable_ai_is_reported_and_ai_services_are_skipped(tmp_path, html_file):
    """Verify that unavailable AI is reported and AI services are skipped.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        html_file: HTML file supplied by the scenario fixture.
    """
    calls: list[str] = []
    events = []
    orchestrator = make_ai_orchestrator(tmp_path, ai_ok=False, calls=calls)

    outcome = await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({1, 6})), events.append)

    assert calls == ["check"]  # Les services IA ne sont jamais construits.
    assert any("IA non disponible" in notice for notice in outcome.notices)
    assert events[-1].ai_available is False
    # Durées faussées par l'absence d'IA : non enregistrées.
    assert not orchestrator.timing.is_measured("6.1.1")


@pytest.mark.asyncio
async def test_available_ai_uses_ai_services(tmp_path, html_file):
    """Verify that available AI uses AI services.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        html_file: HTML file supplied by the scenario fixture.
    """
    calls: list[str] = []
    orchestrator = make_ai_orchestrator(tmp_path, ai_ok=True, calls=calls)

    outcome = await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({1})))

    assert calls == ["check", "services"]
    assert not any("IA non disponible" in notice for notice in outcome.notices)


@pytest.mark.asyncio
async def test_failing_ai_check_counts_as_unavailable(tmp_path, html_file):
    """Verify that failing AI check counts as unavailable.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        html_file: HTML file supplied by the scenario fixture.
    """

    async def broken_check():
        """Provide the broken check fixture or helper used by this scenario."""
        raise OSError("réseau coupé")

    orchestrator = AuditOrchestrator(
        workspace_root=tmp_path / "workspace",
        registry_factory=registry_factory,
        services_factory=AuditServices,
        enricher_factory=None,
        ai_check=broken_check,
    )

    outcome = await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({1})))

    assert any("IA non disponible" in notice for notice in outcome.notices)


def test_browser_evidence_tests_trigger_rendering():
    """Verify the browser evidence tests trigger rendering scenario."""
    from accessi_code.models.capabilities import Capability
    from accessi_code.service.audit_orchestrator import needs_rendering

    test = make_test("12.9.1", "12.9")
    type(test).optional_capabilities = frozenset({Capability.BROWSER_INTERACTION})

    assert needs_rendering(Registry([test])) is True
    assert needs_rendering(Registry([make_test("1.1.1", "1.1")])) is False


@pytest.mark.asyncio
async def test_browser_evidence_failure_is_reported(tmp_path, html_file):
    """Verify that browser evidence failure is reported.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        html_file: HTML file supplied by the scenario fixture.
    """

    class BrowserFailingEnricher(FakeEnricher):
        """Model the browser failing enricher dependency used by these scenarios."""

        async def enrich(self, context):
            """Simulate context enrichment for the scenario.

            Args:
                context: Audit context prepared for this scenario.

            Returns:
                The result or test double prepared for the scenario.
            """
            self.calls += 1

            class Report:
                """Model the report dependency used by these scenarios."""

                error = None
                non_text_error = None
                browser_evidence_error = "Navigation Chromium : aucun navigateur"

            return Report()

    orchestrator = make_orchestrator(tmp_path, BrowserFailingEnricher())

    outcome = await orchestrator.run(AuditRequest(files=(html_file,), themes=frozenset({3})))

    assert any("aucun navigateur" in notice for notice in outcome.notices)


@pytest.mark.asyncio
async def test_progress_announces_site_capture_only_for_url_audit(orchestrator, html_file):
    """Verify the progress announces site capture only for URL audit scenario.

    Args:
        orchestrator: Audit orchestrator supplied by the fixture.
        html_file: HTML file supplied by the scenario fixture.
    """
    by_url: list = []
    await orchestrator.run(AuditRequest(url="exemple.fr", themes=frozenset({1})), on_progress=by_url.append)
    assert by_url and all(progress.site_url == "https://exemple.fr/" for progress in by_url)

    by_files: list = []
    request = AuditRequest(files=(html_file,), url="exemple.fr", themes=frozenset({1}))
    await orchestrator.run(request, on_progress=by_files.append)
    assert by_files and all(progress.site_url is None for progress in by_files)
