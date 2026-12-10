import asyncio
import json
import sqlite3
from uuid import uuid4

import pytest
from aiohttp.test_utils import TestClient, TestServer
from pydantic import ValidationError

from accessi_code.extension_api import assistance, engine
from accessi_code.extension_api.__main__ import create_app
from accessi_code.extension_api.catalog import AUTOMATIC_TESTS, CATALOG
from accessi_code.extension_api.jobs import Jobs
from accessi_code.extension_api.snapshot import Snapshot

HEADERS = {"X-AccessiCode-Client": "a" * 64}


def page(**changes):
    return {
        "id": str(uuid4()),
        "url": "https://example.fr/aide?auth=private#ancre",
        "title": "Contact support@example.fr",
        "mode": "quick",
        "retain": True,
        "viewport": [1200, 800],
        "nodes": [
            {"ref": 1, "tag": "html", "attrs": {"lang": "fr"}},
            {"ref": 2, "tag": "head", "parent": 1},
            {"ref": 3, "tag": "title", "parent": 2, "text": "Commandes"},
            {"ref": 4, "tag": "body", "parent": 1},
            {
                "ref": 5,
                "tag": "iframe",
                "parent": 4,
                "selector": "html:nth-of-type(1) > body:nth-of-type(1) > iframe:nth-of-type(1)",
                "visible": True,
            },
            {
                "ref": 6,
                "tag": "p",
                "parent": 4,
                "text": "Un texte clair",
                "visible": True,
                "contrast": {
                    "color": "rgb(190, 190, 190)",
                    "background": "rgb(255, 255, 255)",
                    "size": 16,
                    "weight": 400,
                },
            },
            {"ref": 7, "tag": "a", "parent": 4, "visible": True, "attrs": {"href": "#resource"}},
            {"ref": 8, "tag": "a", "parent": 4, "visible": True, "text": "Cliquez ici", "attrs": {"href": "#resource"}},
        ],
        "limitations": ["frames"],
        **changes,
    }


@pytest.mark.asyncio
async def test_real_engine_report_has_catalog_and_traceable_evidence():
    snapshot = Snapshot.model_validate(page())
    updates = []
    report = await engine.run(snapshot, lambda *args, **kwargs: updates.append((args, kwargs)), 0)
    criteria = {c["id"]: c for c in report["criteria"]}
    assert len(criteria) == 106
    assert len(report["themes"]) == 13
    assert report["totalTests"] == len(AUTOMATIC_TESTS)
    assert sum(report["summary"].values()) + report["outOfScopeCriteria"] == 106
    assert report["title"] == "Contact [masqué]"
    assert report["url"] == "https://example.fr/aide"
    assert criteria["2.1"]["status"] == criteria["3.2"]["status"] == criteria["6.2"]["status"] == "non_compliant"
    assert criteria["2.1"]["findings"][0]["evidence"]["ref"] == 5
    assert criteria["3.2"]["findings"][0]["evidence"]["details"]["mesure"]["size"] == 16
    assert criteria["6.2"]["findings"][0]["evidence"]["ref"] == 7
    assert criteria["8.5"]["status"] == "compliant"
    assert criteria["1.3"]["status"] is None
    assert criteria["5.4"]["status"] is None
    assert criteria["8.4"]["status"] == "manual_review"
    assert all(c["tests"] and c["officialReference"].endswith(c["id"]) for c in criteria.values())
    assert ("visual", "skipped") == next(args[:2] for args, _ in updates if args[0] == "visual")
    assert max(kw.get("completedTests", 0) for _, kw in updates) == len(AUTOMATIC_TESTS)
    assert all(kw.get("progress") is None for args, kw in updates if args[0] != "automatic")


def test_snapshot_rejects_raw_form_values_and_unknown_refs():
    payload = page()
    payload["nodes"].append({"ref": 12, "tag": "input", "parent": 4, "attrs": {"value": "SECRET"}})
    with pytest.raises(ValidationError):
        Snapshot.model_validate(payload)
    with pytest.raises(ValidationError):
        Snapshot.model_validate(page(checks=[{"rule": "button-name", "ref": 902}]))


def test_catalogue_contains_every_registered_extension_control():
    official = {
        test["id"] for theme in CATALOG["themes"] for criterion in theme["criteria"] for test in criterion["tests"]
    }
    assert AUTOMATIC_TESTS <= official


def test_invalid_ai_outputs_cannot_enter_the_report():
    supplied = assistance.candidates(Snapshot.model_validate(page()), visual=False)
    index = next(index for index, item in enumerate(supplied, 1) if item.node.ref == 8)
    assert assistance.validate_observations(json.dumps({"observations": [index]}), supplied)[0].node.ref == 8
    for output in [
        '{"observations":[999]}',
        '{"observations":[24]}',
        '{"observations":[1],"criterion":"999.9"}',
        '{"observations":[{"status":"compliant"}]}',
        '{"observations":["1"]}',
    ]:
        with pytest.raises(ValueError):
            assistance.validate_observations(output, supplied)


@pytest.mark.asyncio
async def test_manual_review_requires_an_observation_or_a_partial_test(monkeypatch):
    async def observe_ambiguous_link(_snapshot, candidates, _image):
        return [candidate for candidate in candidates if candidate.node.ref == 8]

    monkeypatch.setattr(assistance, "analyze", observe_ambiguous_link)
    payload = page(mode="full", checks=[{"rule": "button-name", "ref": 9}])
    payload["nodes"].append({"ref": 9, "tag": "button", "parent": 4, "visible": True})
    report = await engine.run(Snapshot.model_validate(payload), lambda *_, **__: None, 0)
    criteria = {criterion["id"]: criterion for criterion in report["criteria"]}
    assert criteria["6.1"]["status"] == "manual_review"
    assert criteria["7.1"]["status"] == "manual_review"
    assert criteria["8.6"]["evaluationMethod"] == "ai"
    assert criteria["8.6"]["status"] is None
    assert criteria["12.9"]["status"] is None


@pytest.mark.asyncio
async def test_scheduled_contrast_tests_report_missing_data():
    payload = page()
    payload["nodes"][5].pop("contrast")
    report = await engine.run(Snapshot.model_validate(payload), lambda *_, **__: None, 0)
    contrast = next(criterion for criterion in report["criteria"] if criterion["id"] == "3.2")
    assert contrast["status"] == "not_tested"
    assert len(contrast["tests"]) == 5
    assert all(
        test["summary"] == "Mesures de contraste du texte indisponibles pour ce contrôle." for test in contrast["tests"]
    )


@pytest.mark.asyncio
async def test_browser_dom_runs_media_table_list_and_landmark_tests():
    payload = page()
    payload["nodes"].extend(
        [
            {"ref": 9, "tag": "nav", "parent": 4, "visible": True},
            {"ref": 10, "tag": "ul", "parent": 9, "visible": True},
            {"ref": 11, "tag": "li", "parent": 10, "visible": True, "text": "Navigation"},
            {"ref": 12, "tag": "table", "parent": 4, "visible": True},
            {"ref": 13, "tag": "thead", "parent": 12, "visible": True},
            {"ref": 14, "tag": "tr", "parent": 13, "visible": True},
            {"ref": 15, "tag": "th", "parent": 14, "visible": True, "attrs": {"scope": "col"}, "text": "Article"},
            {"ref": 16, "tag": "video", "parent": 4, "visible": True},
            {"ref": 17, "tag": "track", "parent": 16, "attrs": {"kind": "captions", "src": "#resource"}},
        ]
    )
    report = await engine.run(Snapshot.model_validate(payload), lambda *_, **__: None, 0)
    criteria = {criterion["id"]: criterion for criterion in report["criteria"]}
    assert all(criteria[ref]["evaluated"] for ref in ["4.3", "5.6", "9.3", "12.6"])
    assert criteria["4.3"]["status"] == "manual_review"
    assert criteria["4.3"]["findings"][0]["evidence"]["ref"] == 16
    assert criteria["4.3"]["tests"][1]["status"] is None


@pytest.mark.asyncio
async def test_http_lifecycle_resume_stream_isolation_and_deletion(tmp_path):
    database = tmp_path / "jobs.db"
    payload = page()
    url = f"/api/extension/analyses/{payload['id']}"
    async with TestClient(TestServer(create_app(database, token="test-token"))) as client:
        assert (await client.post("/api/extension/analyses", json=payload, headers=HEADERS)).status == 401
        client_headers = {**HEADERS, "Authorization": "Bearer test-token"}
        first = await client.post("/api/extension/analyses", json=payload, headers=client_headers)
        assert first.status == 202
        assert (await first.json())["id"] == payload["id"]
        second = await client.post("/api/extension/analyses", json=payload, headers=client_headers)
        assert (await second.json())["id"] == payload["id"]
        stream = await client.get(url + "/events", headers=client_headers)
        states = [json.loads(line[6:]) for line in (await stream.text()).splitlines() if line.startswith("data: ")]
        assert states[0]["status"] == "queued"
        assert any(state["stage"] == "automatic" and state["progress"] == 100 for state in states)
        assert states[-1]["status"] == "completed"
        assert states[-1]["steps"]["report"]["status"] == "done"
        replay = await client.get(
            url + "/events", headers={**client_headers, "Last-Event-ID": str(states[3]["revision"])}
        )
        replayed = [json.loads(line[6:]) for line in (await replay.text()).splitlines() if line.startswith("data: ")]
        assert replayed == states[4:]
        assert (await client.get(url, headers={**client_headers, "X-AccessiCode-Client": "b" * 64})).status == 404
        saved = await (await client.get(url + "/report", headers=client_headers)).json()
        legacy = next(criterion for criterion in saved["criteria"] if criterion["id"] == "12.9")
        legacy["status"] = "manual_review"
        legacy["tests"][0]["status"] = "not_tested"
        total_outside = saved.pop("outOfScopeCriteria")
        with sqlite3.connect(database) as db:
            db.execute("UPDATE analyses SET report = ? WHERE id = ?", (json.dumps(saved), payload["id"]))
    async with TestClient(TestServer(create_app(database))) as client:
        record = await client.get(url + "/report", headers=HEADERS)
        report = await record.json()
        assert report["totalCriteria"] == 106
        restored = next(criterion for criterion in report["criteria"] if criterion["id"] == "12.9")
        assert restored["status"] is None
        assert restored["tests"][0]["status"] is None
        assert report["outOfScopeCriteria"] == total_outside
        assert (await client.delete(url, headers=HEADERS)).status == 204
        assert (await client.get(url, headers=HEADERS)).status == 404
        assert (await client.post("/api/extension/analyses", json=payload, headers=HEADERS)).status == 409


@pytest.mark.asyncio
async def test_cancellation_and_backend_restart(tmp_path, monkeypatch):
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def slow_run(*_):
        started.set()
        try:
            await asyncio.sleep(30)
        finally:
            cancelled.set()

    monkeypatch.setattr(engine, "run", slow_run)
    path = tmp_path / "jobs.db"
    snapshots = [Snapshot.model_validate(page()) for _ in range(2)]
    jobs = Jobs(path)
    for snapshot in snapshots:
        jobs.start("owner", snapshot)
    await asyncio.wait_for(started.wait(), 2)
    first, second = [str(snapshot.id) for snapshot in snapshots]
    assert jobs.cancel("owner", first)["status"] == "cancelled"
    await asyncio.wait_for(cancelled.wait(), 2)
    await jobs.close()
    restored = Jobs(path)
    assert restored.status("owner", first)["status"] == "cancelled"
    assert restored.status("owner", second)["status"] == "expired"
    await restored.close()


@pytest.mark.asyncio
async def test_unavailable_models_leave_partial_report(monkeypatch):
    async def unavailable(*_):
        raise OSError("Ollama indisponible")

    monkeypatch.setattr(assistance, "analyze", unavailable)
    updates = []
    report = await engine.run(Snapshot.model_validate(page(mode="full")), lambda *args, **_: updates.append(args), 0)
    assert any(args[:2] == ("semantic", "error") for args in updates)
    assert any("Gemma indisponible" in note for note in report["limitations"])
    assert report["summary"]["non_compliant"] > 0
