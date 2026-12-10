"""Lancement avec python -m accessi_code.extension_api."""

import argparse
import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
from pathlib import Path
from uuid import UUID

from aiohttp import web
from pydantic import ValidationError

from accessi_code.extension_api.catalog import VERSION
from accessi_code.extension_api.jobs import ACTIVE, AnalysisClosedError, Jobs
from accessi_code.extension_api.snapshot import Snapshot

STORE = web.AppKey("jobs", Jobs)
OWNER = "owner"
ROOT = "/api/extension"


def _response(value, *, status=200):
    return web.json_response(value, status=status, headers={"Cache-Control": "no-store"})


def _job_id(request):
    try:
        return str(UUID(request.match_info["id"]))
    except ValueError:
        raise web.HTTPNotFound() from None


async def health(_request):
    return _response({"service": "AccessiCode", "version": VERSION, "apiVersion": 1})


async def start(request):
    try:
        snapshot = Snapshot.model_validate_json(await request.read())
        state = request.app[STORE].start(request[OWNER], snapshot)
    except ValidationError:
        return _response({"message": "Données de collecte invalides ou trop volumineuses."}, status=400)
    except OverflowError:
        return _response({"message": "Trop d’analyses en cours. Réessayez dans quelques instants."}, status=429)
    except AnalysisClosedError:
        return _response({"message": "L’analyse a déjà été annulée ou supprimée."}, status=409)
    return _response(state, status=202)


async def status(request):
    state = request.app[STORE].status(request[OWNER], _job_id(request))
    return _response(state) if state else _response({"message": "L’analyse a expiré ou a été supprimée."}, status=404)


async def report(request):
    record = request.app[STORE].report(request[OWNER], _job_id(request))
    return _response(record) if record else _response({"message": "Rapport indisponible."}, status=404)


async def cancel(request):
    state = request.app[STORE].cancel(request[OWNER], _job_id(request))
    return _response(state) if state else _response({"message": "Analyse introuvable."}, status=404)


async def delete(request):
    request.app[STORE].delete(request[OWNER], _job_id(request))
    return web.Response(status=204, headers={"Cache-Control": "no-store"})


async def events(request):
    job_id = _job_id(request)
    jobs = request.app[STORE]
    owner = request[OWNER]
    if jobs.status(owner, job_id) is None:
        raise web.HTTPNotFound()
    stream = web.StreamResponse(
        headers={
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
        }
    )
    await stream.prepare(request)
    header = request.headers.get("Last-Event-ID", "")
    revision = int(header) if re.fullmatch(r"[0-9]{1,9}", header) else -1
    try:
        for tick in range(120):
            state = jobs.status(owner, job_id)
            if state is None:
                break
            updates = jobs.events_since(owner, job_id, revision)
            if not updates and revision < state["revision"]:
                # Rapports enregistrés avant la persistance des événements.
                updates = [(state["revision"], json.dumps(state, ensure_ascii=False))]
            for event_id, data in updates:
                await stream.write(f"id: {event_id}\nevent: progress\ndata: {data}\n\n".encode())
                revision = event_id
            if not updates and tick % 40 == 0:
                await stream.write(b": keepalive\n\n")
            if state["status"] not in ACTIVE:
                break
            await asyncio.sleep(0.25)
        await stream.write_eof()
    except ConnectionError:
        pass
    return stream


def create_app(path: Path, token: str = "") -> web.Application:
    @web.middleware
    async def authorize(request, handler):
        if token and not hmac.compare_digest(
            request.headers.get("Authorization", "").encode(), f"Bearer {token}".encode()
        ):
            return _response({"message": "Jeton d’accès au backend manquant ou invalide."}, status=401)
        key = request.headers.get("X-AccessiCode-Client", "")
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            return _response({"message": "Identifiant d’installation invalide."}, status=401)
        request[OWNER] = hashlib.sha256(key.encode()).hexdigest()
        return await handler(request)

    async def storage(app):
        app[STORE] = Jobs(path)

        async def purge():
            while True:
                await asyncio.sleep(300)
                app[STORE].purge()

        cleanup = asyncio.create_task(purge())
        yield
        cleanup.cancel()
        await asyncio.gather(cleanup, return_exceptions=True)
        await app[STORE].close()

    app = web.Application(middlewares=[authorize], client_max_size=4_000_000)
    app.cleanup_ctx.append(storage)
    app.add_routes(
        [
            web.get(f"{ROOT}/health", health),
            web.post(f"{ROOT}/analyses", start),
            web.get(f"{ROOT}/analyses/{{id}}", status),
            web.get(f"{ROOT}/analyses/{{id}}/events", events),
            web.get(f"{ROOT}/analyses/{{id}}/report", report),
            web.post(f"{ROOT}/analyses/{{id}}/cancel", cancel),
            web.delete(f"{ROOT}/analyses/{{id}}", delete),
        ]
    )
    return app


def main():
    parser = argparse.ArgumentParser(description="API AccessiCode pour l’extension")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--database", type=Path, default=Path("workspace/extension.sqlite3"))
    args = parser.parse_args()
    token = os.environ.get("ACCESSICODE_EXTENSION_TOKEN", "")
    if args.host not in {"127.0.0.1", "::1", "localhost"} and len(token) < 32:
        parser.error("Configurez ACCESSICODE_EXTENSION_TOKEN (32 caractères minimum) pour une écoute distante.")
    logging.basicConfig(level=logging.INFO)
    web.run_app(create_app(args.database, token), host=args.host, port=args.port, access_log=None)


if __name__ == "__main__":
    main()
