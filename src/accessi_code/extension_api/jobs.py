"""Persistance des analyses de navigateur et exécution asynchrone bornée."""

import asyncio
import json
import logging
import sqlite3
from pathlib import Path
from time import time

from accessi_code.extension_api import engine
from accessi_code.extension_api.snapshot import Snapshot

logger = logging.getLogger(__name__)
ACTIVE = {"queued", "running"}


class AnalysisClosedError(ValueError):
    """Un lancement en retard tente de rouvrir une analyse déjà supprimée ou annulée."""


class Jobs:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA secure_delete = ON")
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS analyses ("
            "id TEXT NOT NULL, owner TEXT NOT NULL, state TEXT NOT NULL, report TEXT, expires INTEGER NOT NULL,"
            "PRIMARY KEY (owner, id))"
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS closed_analyses ("
            "id TEXT NOT NULL, owner TEXT NOT NULL, expires INTEGER NOT NULL, PRIMARY KEY (owner, id))"
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS analysis_events ("
            "owner TEXT NOT NULL, id TEXT NOT NULL, revision INTEGER NOT NULL, state TEXT NOT NULL,"
            "PRIMARY KEY (owner, id, revision), "
            "FOREIGN KEY (owner, id) REFERENCES analyses(owner, id) ON DELETE CASCADE"
            ")"
        )
        self.tasks: dict[tuple[str, str], asyncio.Task] = {}
        self.slots = asyncio.Semaphore(1)
        self.purge()
        for owner, state in self.db.execute("SELECT owner, state FROM analyses").fetchall():
            state = json.loads(state)
            if state["status"] in ACTIVE:
                self._end(owner, state, "expired", "Le service a redémarré pendant l’analyse. Relancez-la.")

    def purge(self):
        with self.db:
            self.db.execute("DELETE FROM analyses WHERE expires <= ?", (int(time()),))
            self.db.execute("DELETE FROM closed_analyses WHERE expires <= ?", (int(time()),))

    def _remember_closed(self, owner: str, job_id: str):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO closed_analyses VALUES (?, ?, ?)", (job_id, owner, int(time()) + 1200)
            )

    async def close(self):
        for task in self.tasks.values():
            task.cancel()
        await asyncio.gather(*self.tasks.values(), return_exceptions=True)
        self.db.close()

    def _row(self, owner: str, job_id: str):
        return self.db.execute(
            "SELECT state, report FROM analyses WHERE owner = ? AND id = ? AND expires > ?",
            (owner, job_id, int(time())),
        ).fetchone()

    def status(self, owner: str, job_id: str) -> dict | None:
        row = self._row(owner, job_id)
        return json.loads(row[0]) if row else None

    def report(self, owner: str, job_id: str) -> dict | None:
        row = self._row(owner, job_id)
        if not row or not row[1]:
            return None
        report = json.loads(row[1])
        report["summary"], report["outOfScopeCriteria"] = engine.summarize_criteria(report["criteria"])
        return report

    def events_since(self, owner: str, job_id: str, revision: int) -> list[tuple[int, str]]:
        return self.db.execute(
            "SELECT revision, state FROM analysis_events WHERE owner = ? AND id = ? AND revision > ? ORDER BY revision",
            (owner, job_id, revision),
        ).fetchall()

    def _record_event(self, owner: str, state: dict, encoded: str):
        self.db.execute(
            "INSERT INTO analysis_events VALUES (?, ?, ?, ?)", (owner, state["id"], state["revision"], encoded)
        )

    def _save(self, owner: str, state: dict, report: dict | None = None):
        state["revision"] += 1
        encoded = json.dumps(state, ensure_ascii=False)
        with self.db:
            updated = self.db.execute(
                "UPDATE analyses SET state = ?, report = ? WHERE owner = ? AND id = ?",
                (encoded, json.dumps(report, ensure_ascii=False) if report else None, owner, state["id"]),
            )
            if updated.rowcount:
                self._record_event(owner, state, encoded)

    def _end(self, owner: str, state: dict, status: str, message: str, report: dict | None = None):
        if status != "completed":
            for stage in state["steps"].values():
                if stage["status"] == "running":
                    stage.update(status="error" if status != "cancelled" else "skipped", message=message)
        state.update(status=status, message=message, finishedAt=int(time() * 1000), progress=None)
        if report is not None:
            state["summary"] = report["summary"]
        self._save(owner, state, report)

    def start(self, owner: str, snapshot: Snapshot) -> dict:
        job_id = str(snapshot.id)
        existing = self.status(owner, job_id)
        if existing is not None:
            return existing
        if self.db.execute(
            "SELECT 1 FROM closed_analyses WHERE owner = ? AND id = ? AND expires > ?",
            (owner, job_id, int(time())),
        ).fetchone():
            raise AnalysisClosedError
        if len(self.tasks) >= 5 or sum(key[0] == owner for key in self.tasks) >= 2:
            raise OverflowError
        started = int(time() * 1000) - snapshot.collection_ms
        state = {
            "id": job_id,
            "status": "queued",
            "stage": "initialization",
            "revision": 0,
            "message": "Analyse en file d’attente.",
            "startedAt": started,
            "finishedAt": None,
            "progress": None,
            "completedTests": 0,
            "executedTests": 0,
            "totalTests": 0,
            "evaluatedCriteria": 0,
            "issues": 0,
            "steps": {stage: {"status": "waiting", "message": ""} for stage in engine.STAGES},
        }
        state["steps"]["initialization"] = {"status": "running", "message": state["message"]}
        encoded = json.dumps(state, ensure_ascii=False)
        with self.db:
            self.db.execute(
                "INSERT INTO analyses VALUES (?, ?, ?, NULL, ?)",
                (job_id, owner, encoded, int(time()) + (604800 if snapshot.retain else 3600)),
            )
            self._record_event(owner, state, encoded)
        key = (owner, job_id)
        task = asyncio.create_task(self._run(owner, snapshot, state))
        self.tasks[key] = task
        task.add_done_callback(lambda _: self.tasks.pop(key, None))
        return state

    async def _run(self, owner: str, snapshot: Snapshot, state: dict):
        def progress(stage: str, status: str, message: str, **metrics):
            previous = state["stage"]
            if stage != previous and state["steps"][previous]["status"] == "running":
                state["steps"][previous]["status"] = "done"
            state["steps"][stage] = {"status": status, "message": message}
            progress_value = metrics.pop("progress", None)
            state.update(status="running", stage=stage, message=message, progress=progress_value, **metrics)
            self._save(owner, state)

        try:
            async with asyncio.timeout(900), self.slots:
                report = await engine.run(snapshot, progress, state["startedAt"])
                state["steps"]["report"] = {"status": "done", "message": "Rapport enregistré."}
                self._end(owner, state, "completed", "Rapport disponible.", report)
        except TimeoutError:
            self._end(owner, state, "expired", "L’analyse a dépassé le délai maximal.")
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Échec du traitement AccessiCode %s", state["id"])
            self._end(owner, state, "failed", "Erreur serveur pendant l’analyse.")

    def cancel(self, owner: str, job_id: str) -> dict | None:
        state = self.status(owner, job_id)
        if state is None:
            self._remember_closed(owner, job_id)
        if state and state["status"] in ACTIVE:
            task = self.tasks.get((owner, job_id))
            if task:
                task.cancel()
            self._end(owner, state, "cancelled", "Analyse annulée.")
        return state

    def delete(self, owner: str, job_id: str) -> None:
        self.cancel(owner, job_id)
        self._remember_closed(owner, job_id)
        with self.db:
            self.db.execute("DELETE FROM analyses WHERE owner = ? AND id = ?", (owner, job_id))
