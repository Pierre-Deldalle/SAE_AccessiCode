import pytest

from accessi_code.review.resolve import resolve_report


def report():
    """Provide the report fixture or helper used by this scenario.

    Returns:
        The result or test double prepared for the scenario.
    """
    return {
        "audit_id": "test",
        "status": "needs_review",
        "criteria": [
            {
                "criterion_id": "11.4",
                "status": "needs_review",
                "summary": "",
                "tests": [
                    {
                        "test_id": "11.4.1",
                        "criterion_id": "11.4",
                        "status": "needs_review",
                        "summary": "À vérifier",
                        "findings": [{"element": "input#x", "message": "?"}],
                        "tested_elements": 1,
                        "metadata": {},
                    }
                ],
            }
        ],
        "statistics": {"needs_review_tests": 1},
    }


def decision(status="pass"):
    """Provide the decision fixture or helper used by this scenario.

    Args:
        status: Status supplied to or expected from the check.

    Returns:
        The result or test double prepared for the scenario.
    """
    result = {
        "test_id": "11.4.1",
        "status": status,
        "reviewer": "Auditeur RGAA",
        "reason": "Contrôle visuel effectué sur le rendu à 1366 px.",
        "evidence": {"capture": "capture-01.png", "champ": "input#x"},
    }
    if status == "fail":
        result["findings"] = [
            {
                "element": "input#x",
                "message": "Étiquette éloignée du champ.",
                "recommendation": "Rapprocher l'étiquette.",
            }
        ]
    return result


@pytest.mark.parametrize("status", ["pass", "fail", "not_applicable"])
def test_valid_review_updates_report_and_statistics(status):
    """Verify the valid review updates report and statistics scenario.

    Args:
        status: Status supplied to or expected from the check.
    """
    original = report()
    resolved = resolve_report(original, [decision(status)])
    assert original["criteria"][0]["tests"][0]["status"] == "needs_review"
    assert resolved["criteria"][0]["tests"][0]["status"] == status
    assert resolved["statistics"]["needs_review_tests"] == 0
    assert resolved["criteria"][0]["tests"][0]["metadata"]["manual_review"]["reviewer"]


@pytest.mark.parametrize(
    "change",
    [
        {"reviewer": ""},
        {"reason": ""},
        {"evidence": {}},
        {"status": "error"},
        {"test_id": "inconnu"},
    ],
)
def test_invalid_review_rejected(change):
    """Verify the invalid review rejected scenario.

    Args:
        change: Scenario value for change.
    """
    data = decision()
    data.update(change)
    with pytest.raises(ValueError):
        resolve_report(report(), [data])


def test_fail_without_precise_finding_rejected():
    """Verify the fail without precise finding rejected scenario."""
    data = decision("fail")
    data["findings"] = []
    with pytest.raises(ValueError):
        resolve_report(report(), [data])


def test_duplicate_decisions_rejected():
    """Verify the duplicate decisions rejected scenario."""
    with pytest.raises(ValueError):
        resolve_report(report(), [decision(), decision()])


def test_empty_decisions_keep_review():
    """Verify the empty decisions keep review scenario."""
    assert resolve_report(report(), [])["statistics"]["needs_review_tests"] == 1
