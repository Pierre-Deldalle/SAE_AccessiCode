"""Tests de la progression réelle : runner, orchestrateur et modèle."""

from pathlib import Path

import pytest

from accessi_code.models.audit_context import AuditContext
from accessi_code.models.result import TestResult as Result
from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.base import RGAATest
from accessi_code.rgaa.registry import TestRegistry as Registry
from accessi_code.rgaa.runner import TestRunner as Runner
from accessi_code.service.audit_orchestrator import AuditOrchestrator, AuditRequest
from accessi_code.service.audit_progress import AuditProgress, AuditStep


def make_test(test_id: str, criterion_id: str = "1.1", error: Exception | None = None):
    """Prepare the test used by the scenario.

    Args:
        test_id: Identifier of the check exercised by the scenario.
        criterion_id: Scenario value for criterion ID.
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
            if error is not None:
                raise error
            return Result(test_id=test_id, criterion_id=criterion_id, status=Status.PASS, summary="ok")

    FakeTest.test_id = test_id
    FakeTest.criterion_id = criterion_id
    return FakeTest()


def context(tmp_path: Path) -> AuditContext:
    """Provide the context fixture or helper used by this scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.

    Returns:
        The result or test double prepared for the scenario.
    """
    return AuditContext(audit_id="a", workspace_path=tmp_path, files=[])


@pytest.mark.asyncio
async def test_runner_reports_each_test(tmp_path):
    """Verify that runner reports each test.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    calls = []
    runner = Runner(Registry([make_test("1.1.1"), make_test("1.1.2")]))
    await runner.run_all(context(tmp_path), lambda done, total, r: calls.append((done, total, r.test_id)))
    assert calls == [(1, 2, "1.1.1"), (2, 2, "1.1.2")]


@pytest.mark.asyncio
async def test_runner_accepts_async_callback(tmp_path):
    """Verify that runner accepts async callback.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    calls = []

    async def on_progress(done, total, result):
        """Provide the on progress fixture or helper used by this scenario.

        Args:
            done: Scenario value for done.
            total: Scenario value for total.
            result: Scenario value for result.
        """
        calls.append(done)

    await Runner(Registry([make_test("1.1.1")])).run_all(context(tmp_path), on_progress)
    assert calls == [1]


@pytest.mark.asyncio
async def test_broken_callback_does_not_stop_audit(tmp_path):
    """Verify that broken callback does not stop audit.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """

    def broken(*_):
        """Provide the broken fixture or helper used by this scenario.

        Args:
            *_: Scenario value for .
        """
        raise RuntimeError("affichage cassé")

    results = await Runner(Registry([make_test("1.1.1"), make_test("1.1.2")])).run_all(context(tmp_path), broken)
    assert [r.status for r in results] == [Status.PASS, Status.PASS]


@pytest.mark.asyncio
async def test_runner_without_callback_is_unchanged(tmp_path):
    """Verify that runner without callback is unchanged.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    results = await Runner(Registry([make_test("1.1.1")])).run_all(context(tmp_path))
    assert len(results) == 1


@pytest.mark.asyncio
async def test_orchestrator_progress_sequence(tmp_path):
    """Verify the orchestrator progress sequence scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    html = tmp_path / "page.html"
    html.write_text("<html lang='fr'><body></body></html>", encoding="utf-8")

    def registry():
        """Provide the registry fixture or helper used by this scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        return Registry([make_test("1.1.1"), make_test("1.1.2", error=RuntimeError("boom"))])

    orchestrator = AuditOrchestrator(workspace_root=tmp_path / "ws", registry_factory=registry, services_factory=None)
    events: list[AuditProgress] = []
    await orchestrator.run(AuditRequest(files=(html,), themes=frozenset({1})), events.append)

    assert [(e.step, e.done_tests, e.total_tests) for e in events] == [
        (AuditStep.PREPARATION, 0, 2),
        (AuditStep.TESTS, 0, 2),
        (AuditStep.TESTS, 1, 2),
        (AuditStep.TESTS, 2, 2),
        (AuditStep.SYNTHESIS, 2, 2),
        (AuditStep.DONE, 2, 2),
    ]
    # Le temps écoulé est toujours fourni et ne diminue jamais.
    elapsed = [e.elapsed_seconds for e in events]
    assert all(value is not None for value in elapsed)
    assert elapsed == sorted(elapsed)
    assert events[-1].remaining_seconds == 0.0
    assert events[-1].error_test_ids == ("1.1.2",)


def test_percent_only_when_known():
    """Verify the percent only when known scenario."""
    assert AuditProgress(AuditStep.PREPARATION, total_tests=4).percent is None
    assert AuditProgress(AuditStep.TESTS, total_tests=0).percent is None
    assert AuditProgress(AuditStep.TESTS, done_tests=1, total_tests=4).percent == 25
    assert AuditProgress(AuditStep.DONE, done_tests=4, total_tests=4).percent == 100


@pytest.mark.asyncio
async def test_orchestrator_counts_tokens_and_gives_a_time_floor(tmp_path):
    """Verify that orchestrator counts tokens and gives a time floor.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    from accessi_code.ai.token_usage import TokenUsage, record_response

    html = tmp_path / "page.html"
    html.write_text("<html lang='fr'><body></body></html>", encoding="utf-8")

    def ai_test(test_id: str):
        """Provide the AI test fixture or helper used by this scenario.

        Args:
            test_id: Identifier of the check exercised by the scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        test = make_test(test_id)
        original = test.run

        async def run(context, services=None):
            """Simulate check execution for the scenario.

            Args:
                context: Audit context prepared for this scenario.
                services: Audit services or test doubles available to the check.

            Returns:
                The result or test double prepared for the scenario.
            """
            record_response({"prompt_eval_count": 900, "eval_count": 100})  # un appel à l'IA
            return await original(context, services)

        test.run = run
        return test

    def registry():
        """Provide the registry fixture or helper used by this scenario.

        Returns:
            The result or test double prepared for the scenario.
        """
        return Registry([ai_test("1.1.1"), ai_test("1.1.2")])

    orchestrator = AuditOrchestrator(workspace_root=tmp_path / "ws", registry_factory=registry, services_factory=None)
    usage = TokenUsage()
    events: list[AuditProgress] = []
    outcome = await orchestrator.run(
        AuditRequest(files=(html,), themes=frozenset({1})), events.append, token_usage=usage
    )

    assert [e.tokens_used for e in events if e.step == AuditStep.TESTS] == [0, 1000, 2000]
    assert outcome.tokens_used == usage.total == 2000
    assert outcome.duration_seconds > 0
    # Le plancher (tests pas encore commencés) ne dépasse jamais le temps restant.
    for event in events:
        if event.remaining_floor_seconds is not None:
            assert event.remaining_floor_seconds <= event.remaining_seconds + 1e-9
