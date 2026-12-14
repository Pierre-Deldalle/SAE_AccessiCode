from pathlib import Path

import pytest

from accessi_code.models.audit_result import AuditResult, CriterionResult
from accessi_code.models.result import Finding, TestResult, TestStatus
from accessi_code.service.saved_audits import SavedAuditStore, clean_name
from accessi_code.service.theme_summary import ThemeState, summarize_themes


def _summaries():
    """Provide the summaries fixture or helper used by this scenario.

    Returns:
        The result or test double prepared for the scenario.
    """
    finding = Finding(
        element="img",
        message="Image sans alternative.",
        recommendation="Ajouter un attribut alt.",
        evidence={"src": "logo.png", "path": Path("a/b")},
        line=12,
        snippet='<img src="logo.png">',
        file="https://exemple.fr/",
    )
    test = TestResult(
        test_id="1.1.1",
        criterion_id="1.1",
        status=TestStatus.FAIL,
        summary="1 image sans alternative.",
        findings=[finding],
        tested_elements=3,
        metadata={"missing_capabilities": ("dom",)},
    )
    criteria = [
        CriterionResult("1.1", TestStatus.FAIL, "Non conforme", [test]),
        CriterionResult("1.2", TestStatus.PASS, "Conforme", []),
    ]
    result = AuditResult(audit_id="a", status=TestStatus.FAIL, criteria=criteria)
    return summarize_themes(result, selected={1, 2}, implemented={1, 2})


def test_save_then_load_gives_same_results(tmp_path):
    """Verify the save then load gives same results scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    store = SavedAuditStore(tmp_path)
    summaries = _summaries()

    entry = store.save("  Site   IUT ", summaries, ["Un avertissement"], "Durée : 1 min")
    saved = store.load(entry.audit_id)

    assert entry.name == "Site IUT"
    assert saved.entry == entry
    assert saved.notices == ["Un avertissement"]
    assert saved.stats == "Durée : 1 min"
    assert len(saved.summaries) == 13
    theme = saved.summaries[0]
    assert theme.state == ThemeState.SCORED
    assert theme.score == 50
    assert theme.criteria_counts == {TestStatus.FAIL: 1, TestStatus.PASS: 1}
    loaded_finding = theme.criteria[0].tests[0].findings[0]
    assert loaded_finding.line == 12
    assert loaded_finding.file == "https://exemple.fr/"
    assert loaded_finding.evidence["path"] == str(Path("a/b"))
    assert saved.summaries[1].state == ThemeState.NOT_IMPLEMENTED
    assert saved.summaries[2].state == ThemeState.NOT_SELECTED


def test_entries_newest_first_and_same_name_kept(tmp_path):
    """Verify the entries newest first and same name kept scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    store = SavedAuditStore(tmp_path)
    first = store.save("Audit", _summaries(), [])
    second = store.save("Audit", _summaries(), [])

    assert first.audit_id != second.audit_id
    assert [entry.audit_id for entry in store.entries()] == [second.audit_id, first.audit_id]
    assert store.name_exists("audit")
    assert not store.name_exists("Autre")


def test_rename_and_delete(tmp_path):
    """Verify the rename and delete scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    store = SavedAuditStore(tmp_path)
    entry = store.save("Ancien", _summaries(), [])

    renamed = store.rename(entry.audit_id, "Nouveau")
    assert renamed.name == "Nouveau"
    assert store.load(entry.audit_id).entry.name == "Nouveau"

    store.delete(entry.audit_id)
    assert store.entries() == []


def test_empty_name_refused(tmp_path):
    """Verify the empty name refused scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    store = SavedAuditStore(tmp_path)
    with pytest.raises(ValueError):
        store.save("   ", _summaries(), [])


def test_invalid_id_refused(tmp_path):
    """Verify the invalid ID refused scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    store = SavedAuditStore(tmp_path)
    with pytest.raises(ValueError):
        store.load("../secret")


def test_unreadable_files_ignored(tmp_path):
    """Verify the unreadable files ignored scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    store = SavedAuditStore(tmp_path)
    (tmp_path / "abime.json").write_text("{pas du json", encoding="utf-8")
    entry = store.save("Bon", _summaries(), [])

    assert store.entries() == [entry]


def test_missing_directory_gives_empty_list(tmp_path):
    """Verify the missing directory gives empty list scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    assert SavedAuditStore(tmp_path / "absent").entries() == []


def test_clean_name_limits_length():
    """Verify the clean name limits length scenario."""
    assert clean_name("a" * 200) == "a" * 80
    assert clean_name(None) == ""
