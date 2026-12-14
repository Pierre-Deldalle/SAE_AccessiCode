from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from accessi_code.models.audit_context import (
    AuditContext,
)
from accessi_code.models.capabilities import (
    Capability,
)
from accessi_code.models.result import (
    Finding,
)
from accessi_code.models.result import (
    TestResult as Result,
)
from accessi_code.models.result import (
    TestStatus as Status,
)
from accessi_code.rgaa.base import RGAATest
from accessi_code.rgaa.registry import (
    TestRegistry as Registry,
)
from accessi_code.rgaa.runner import (
    TestRunner as Runner,
)


def create_context(
    tmp_path: Path,
    *,
    with_dom: bool = False,
) -> AuditContext:
    """Prepare the context used by the scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        with_dom: Scenario value for with DOM.

    Returns:
        The result or test double prepared for the scenario.
    """
    dom = None

    if with_dom:
        dom = BeautifulSoup(
            "<!DOCTYPE html><html></html>",
            "html.parser",
        )

    return AuditContext(
        audit_id="test-audit",
        workspace_path=tmp_path,
        dom=dom,
    )


class PassingTest(RGAATest):
    """Simulate check fake.pass in tests of the audit machinery."""

    test_id = "fake.pass"
    criterion_id = "fake"

    async def run(
        self,
        context,
        services=None,
    ):
        """Simulate check execution for the scenario.

        Args:
            context: Audit context prepared for this scenario.
            services: Audit services or test doubles available to the check.

        Returns:
            The result or test double prepared for the scenario.
        """
        return Result(
            test_id=self.test_id,
            criterion_id=self.criterion_id,
            status=Status.PASS,
            summary="Succès.",
        )


class SecondPassingTest(RGAATest):
    """Simulate check fake.pass.2 in tests of the audit machinery."""

    test_id = "fake.pass.2"
    criterion_id = "fake"

    async def run(
        self,
        context,
        services=None,
    ):
        """Simulate check execution for the scenario.

        Args:
            context: Audit context prepared for this scenario.
            services: Audit services or test doubles available to the check.

        Returns:
            The result or test double prepared for the scenario.
        """
        return Result(
            test_id=self.test_id,
            criterion_id=self.criterion_id,
            status=Status.PASS,
            summary="Succès 2.",
        )


class CrashingTest(RGAATest):
    """Simulate check fake.crash in tests of the audit machinery."""

    test_id = "fake.crash"
    criterion_id = "fake"

    async def run(
        self,
        context,
        services=None,
    ):
        """Simulate check execution for the scenario.

        Args:
            context: Audit context prepared for this scenario.
            services: Audit services or test doubles available to the check.
        """
        raise RuntimeError("Erreur volontaire")


class RequiresDomTest(RGAATest):
    """Simulate check fake.dom in tests of the audit machinery."""

    test_id = "fake.dom"
    criterion_id = "fake"

    required_capabilities = frozenset(
        {
            Capability.DOM,
        }
    )

    def __init__(self):
        """Initialize the requires DOM test test double with the supplied state."""
        self.executed = False

    async def run(
        self,
        context,
        services=None,
    ):
        """Simulate check execution for the scenario.

        Args:
            context: Audit context prepared for this scenario.
            services: Audit services or test doubles available to the check.

        Returns:
            The result or test double prepared for the scenario.
        """
        self.executed = True

        return Result(
            test_id=self.test_id,
            criterion_id=self.criterion_id,
            status=Status.PASS,
            summary="DOM disponible.",
        )


class InvalidReturnTest(RGAATest):
    """Simulate check fake.invalid in tests of the audit machinery."""

    test_id = "fake.invalid"
    criterion_id = "fake"

    async def run(
        self,
        context,
        services=None,
    ):
        """Simulate check execution for the scenario.

        Args:
            context: Audit context prepared for this scenario.
            services: Audit services or test doubles available to the check.

        Returns:
            The result or test double prepared for the scenario.
        """
        return "pas un Result"


class WrongIdTest(RGAATest):
    """Simulate check fake.expected in tests of the audit machinery."""

    test_id = "fake.expected"
    criterion_id = "fake"

    async def run(
        self,
        context,
        services=None,
    ):
        """Simulate check execution for the scenario.

        Args:
            context: Audit context prepared for this scenario.
            services: Audit services or test doubles available to the check.

        Returns:
            The result or test double prepared for the scenario.
        """
        return Result(
            test_id="fake.wrong",
            criterion_id=self.criterion_id,
            status=Status.PASS,
            summary="Identifiant invalide.",
        )


class ServiceAwareTest(RGAATest):
    """Simulate check fake.services in tests of the audit machinery."""

    test_id = "fake.services"
    criterion_id = "fake"

    def __init__(self):
        """Initialize the service aware test test double with the supplied state."""
        self.received_services = None

    async def run(
        self,
        context,
        services=None,
    ):
        """Simulate check execution for the scenario.

        Args:
            context: Audit context prepared for this scenario.
            services: Audit services or test doubles available to the check.

        Returns:
            The result or test double prepared for the scenario.
        """
        self.received_services = services

        return Result(
            test_id=self.test_id,
            criterion_id=self.criterion_id,
            status=Status.PASS,
            summary="Services reçus.",
        )


@pytest.mark.asyncio
async def test_runner_executes_all_tests_in_order(
    tmp_path,
):
    """Verify the runner executes all tests in order scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    registry = Registry(
        [
            PassingTest(),
            SecondPassingTest(),
        ]
    )

    runner = Runner(registry)

    results = await runner.run_all(create_context(tmp_path))

    assert [result.test_id for result in results] == [
        "fake.pass",
        "fake.pass.2",
    ]


@pytest.mark.asyncio
async def test_missing_capability_returns_not_tested(
    tmp_path,
):
    """Verify that missing capability returns not tested.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    test = RequiresDomTest()

    registry = Registry(
        [
            test,
        ]
    )

    runner = Runner(registry)

    results = await runner.run_all(
        create_context(
            tmp_path,
            with_dom=False,
        )
    )

    assert len(results) == 1

    result = results[0]

    assert result.status == Status.NOT_TESTED

    assert test.executed is False

    assert "dom" in result.metadata["missing_capabilities"]


@pytest.mark.asyncio
async def test_available_capability_executes_test(
    tmp_path,
):
    """Verify the available capability executes test scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    test = RequiresDomTest()

    registry = Registry(
        [
            test,
        ]
    )

    runner = Runner(registry)

    results = await runner.run_all(
        create_context(
            tmp_path,
            with_dom=True,
        )
    )

    assert results[0].status == Status.PASS

    assert test.executed is True


@pytest.mark.asyncio
async def test_exception_becomes_error_and_audit_continues(
    tmp_path,
):
    """Verify the exception becomes error and audit continues scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    registry = Registry(
        [
            CrashingTest(),
            PassingTest(),
        ]
    )

    runner = Runner(registry)

    results = await runner.run_all(create_context(tmp_path))

    assert len(results) == 2

    assert results[0].status == Status.ERROR

    assert results[1].status == Status.PASS

    assert results[0].metadata["error_type"] == "RuntimeError"


@pytest.mark.asyncio
async def test_invalid_return_type_becomes_error(
    tmp_path,
):
    """Verify the invalid return type becomes error scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    registry = Registry(
        [
            InvalidReturnTest(),
        ]
    )

    runner = Runner(registry)

    results = await runner.run_all(create_context(tmp_path))

    assert results[0].status == Status.ERROR

    assert results[0].metadata["error_type"] == "TypeError"


@pytest.mark.asyncio
async def test_wrong_test_id_becomes_error(
    tmp_path,
):
    """Verify the wrong test ID becomes error scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    registry = Registry(
        [
            WrongIdTest(),
        ]
    )

    runner = Runner(registry)

    results = await runner.run_all(create_context(tmp_path))

    assert results[0].status == Status.ERROR


@pytest.mark.asyncio
async def test_services_are_forwarded_to_tests(
    tmp_path,
):
    """Verify that services are forwarded to tests.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    expected_services = object()

    test = ServiceAwareTest()

    registry = Registry(
        [
            test,
        ]
    )

    runner = Runner(
        registry,
        services=expected_services,
    )

    await runner.run_all(create_context(tmp_path))

    assert test.received_services is expected_services


class LocatedFindingsTest(RGAATest):
    """Simulate check fake.located in tests of the audit machinery."""

    test_id = "fake.located"
    criterion_id = "fake"

    async def run(self, context, services=None):
        """Simulate check execution for the scenario.

        Args:
            context: Audit context prepared for this scenario.
            services: Audit services or test doubles available to the check.

        Returns:
            The result or test double prepared for the scenario.
        """
        return Result(
            test_id=self.test_id,
            criterion_id=self.criterion_id,
            status=Status.FAIL,
            summary="Observations situées.",
            findings=[
                Finding("img[index=0]", "Dans la page.", line=12),
                Finding("pub.js", "Dans un script.", line=3, file="js/pub.js"),
                Finding("page", "Sans ligne."),
            ],
        )


@pytest.mark.asyncio
async def test_runner_adds_audited_page_to_located_findings(tmp_path: Path) -> None:
    """Verify the runner adds audited page to located findings scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    page = tmp_path / "source" / "pages" / "contact.html"
    context = create_context(tmp_path)
    context.html_path = page

    [result] = await Runner(Registry([LocatedFindingsTest()])).run_all(context)

    assert [finding.file for finding in result.findings] == ["pages/contact.html", "js/pub.js", None]
