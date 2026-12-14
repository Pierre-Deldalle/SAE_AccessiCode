import pytest

from accessi_code.models.audit_context import (
    AuditContext,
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


class FakeTest(RGAATest):
    """Simulate check fake.1 in tests of the audit machinery."""

    test_id = "fake.1"
    criterion_id = "fake"

    async def run(
        self,
        context: AuditContext,
        services=None,
    ) -> Result:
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
            summary="OK",
        )


class OtherFakeTest(RGAATest):
    """Simulate check fake.2 in tests of the audit machinery."""

    test_id = "fake.2"
    criterion_id = "fake"

    async def run(
        self,
        context: AuditContext,
        services=None,
    ) -> Result:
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
            summary="OK",
        )


def test_register_test():
    """Verify the register test scenario."""
    registry = Registry()

    test = FakeTest()

    registry.register(test)

    assert len(registry) == 1
    assert registry.get("fake.1") is test


def test_register_many_preserves_order():
    """Verify that register many preserves order."""
    first = FakeTest()
    second = OtherFakeTest()

    registry = Registry(
        [
            first,
            second,
        ]
    )

    assert registry.get_all() == (
        first,
        second,
    )


def test_duplicate_test_id_is_rejected():
    """Verify that duplicate test ID is rejected."""
    registry = Registry(
        [
            FakeTest(),
        ]
    )

    with pytest.raises(ValueError):
        registry.register(FakeTest())


def test_register_many_is_atomic():
    """Verify that register many is atomic."""
    registry = Registry()

    tests = [
        FakeTest(),
        FakeTest(),
    ]

    with pytest.raises(ValueError):
        registry.register_many(tests)

    assert len(registry) == 0


def test_invalid_object_is_rejected():
    """Verify that invalid object is rejected."""
    registry = Registry()

    with pytest.raises(TypeError):
        registry.register(
            object()  # type: ignore[arg-type]
        )


def test_contains_test_id():
    """Verify the contains test ID scenario."""
    registry = Registry(
        [
            FakeTest(),
        ]
    )

    assert "fake.1" in registry
    assert "fake.999" not in registry
