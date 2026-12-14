from datetime import datetime

import pytest

from accessi_code.models.audit_result import AuditResult, CriterionResult
from accessi_code.models.result import TestStatus
from accessi_code.service.saved_audits import SavedAuditStore
from accessi_code.service.theme_summary import summarize_themes
from accessi_code.ui import app, saved_audits_view
from accessi_code.ui.pages.resultats_page import reset_updates


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Provide the store fixture or helper used by this scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        monkeypatch: Fixture that replaces dependencies for the duration of the test.

    Returns:
        The result or test double prepared for the scenario.
    """
    store = SavedAuditStore(tmp_path)
    monkeypatch.setattr(saved_audits_view, "_store", store)
    return store


def _summaries():
    """Provide the summaries fixture or helper used by this scenario.

    Returns:
        The result or test double prepared for the scenario.
    """
    criteria = [CriterionResult("1.1", TestStatus.PASS, "Conforme", [])]
    result = AuditResult(audit_id="a", status=TestStatus.PASS, criteria=criteria)
    return summarize_themes(result, selected={1}, implemented={1})


def test_save_audit_writes_file_and_confirms(store):
    """Verify that save audit writes file and confirms.

    Args:
        store: Storage instance prepared for this scenario.
    """
    dialog, error, status = saved_audits_view.save_audit("Mon audit", _summaries(), (["Note"], "1 min"))

    assert dialog["visible"] is False
    assert error["visible"] is False
    assert "Mon audit" in status["value"]
    [entry] = store.entries()
    saved = store.load(entry.audit_id)
    assert saved.notices == ["Note"]
    assert saved.stats == "1 min"


def test_save_audit_without_name_or_results(store):
    """Verify the save audit without name or results scenario.

    Args:
        store: Storage instance prepared for this scenario.
    """
    _, error, _ = saved_audits_view.save_audit("  ", _summaries(), None)
    assert error["visible"] is True
    _, error, _ = saved_audits_view.save_audit("Nom", (), None)
    assert error["visible"] is True
    assert store.entries() == []


def test_duplicate_name_only_warns(store):
    """Verify the duplicate name only warns scenario.

    Args:
        store: Storage instance prepared for this scenario.
    """
    store.save("Doublon", _summaries(), [])

    assert saved_audits_view.duplicate_name_warning("doublon")["visible"] is True
    assert saved_audits_view.duplicate_name_warning("Autre")["visible"] is False

    saved_audits_view.save_audit("Doublon", _summaries(), None)
    assert len(store.entries()) == 2


def test_menu_lists_and_selects(store):
    """Verify that menu lists and selects.

    Args:
        store: Storage instance prepared for this scenario.
    """
    entry = store.save("Audit A", _summaries(), [])

    _, _, audits_list, empty, actions, _, rename_input, _ = saved_audits_view.open_menu()
    assert audits_list["choices"] == [(entry.label, entry.audit_id)]
    assert empty["visible"] is False
    assert actions["visible"] is False

    _, audits_list, _, actions, date, rename_input, _ = saved_audits_view.select_audit(entry.audit_id)
    assert audits_list["value"] == entry.audit_id
    assert actions["visible"] is True
    # Le titre seul est modifiable ; la date est affichée à part.
    assert rename_input["value"] == "Audit A"
    assert saved_audits_view.format_date(entry.saved_at) in date["value"]


def test_empty_menu(store):
    """Verify the empty menu scenario.

    Args:
        store: Storage instance prepared for this scenario.
    """
    _, _, audits_list, empty, *_ = saved_audits_view.open_menu()
    assert audits_list["visible"] is False
    assert empty["visible"] is True


def test_rename_warns_on_duplicate(store):
    """Verify the rename warns on duplicate scenario.

    Args:
        store: Storage instance prepared for this scenario.
    """
    first = store.save("Un", _summaries(), [])
    second = store.save("Deux", _summaries(), [])

    message, *_ = saved_audits_view.rename_audit(second.audit_id, "un")

    assert "renommé" in message["value"]
    assert saved_audits_view.DUPLICATE_NAME_WARNING in message["value"]
    assert store.load(second.audit_id).entry.name == "un"
    assert store.load(first.audit_id).entry.name == "Un"


def test_delete_removes_audit(store):
    """Verify that delete removes audit.

    Args:
        store: Storage instance prepared for this scenario.
    """
    entry = store.save("A supprimer", _summaries(), [])

    message, audits_list, empty, actions, *_ = saved_audits_view.delete_audit(entry.audit_id)

    assert message["value"] == "Audit supprimé."
    assert store.entries() == []
    assert empty["visible"] is True
    assert actions["visible"] is False


def test_open_saved_audit_shows_results(store):
    """Verify the open saved audit shows results scenario.

    Args:
        store: Storage instance prepared for this scenario.
    """
    entry = store.save("A ouvrir", _summaries(), ["Note"], "1 min")

    updates = app.open_saved_audit(entry.audit_id)

    preparation, results, menu, message, summaries, record, *_ = updates
    assert preparation["visible"] is False
    assert results["visible"] is True
    assert menu["visible"] is False
    assert len(summaries) == 13
    assert record == (["Note"], "1 min")
    assert len(updates) == 4 + len(reset_updates())


def test_open_without_selection_shows_message(store):
    """Verify the open without selection shows message scenario.

    Args:
        store: Storage instance prepared for this scenario.
    """
    updates = app.open_saved_audit(None)

    assert updates[3]["visible"] is True
    assert len(updates) == 4 + len(reset_updates())


def test_save_dialog_starts_with_empty_title_and_fixed_date(store):
    """Verify the save dialog starts with empty title and fixed date scenario.

    Args:
        store: Storage instance prepared for this scenario.
    """
    now = datetime(2026, 12, 10, 14, 32)

    dialog, name, date, warning, error = saved_audits_view.open_save_dialog(now)

    assert dialog["visible"] is True
    assert name["value"] == ""
    assert "10/12/2026 à 14:32" in date["value"]
    assert warning["visible"] is False
    assert error["visible"] is False
