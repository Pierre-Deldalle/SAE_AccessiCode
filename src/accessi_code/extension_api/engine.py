"""Exécute le moteur RGAA partagé sur la projection du document affiché."""

import asyncio
import base64
import logging
from collections import Counter, defaultdict
from collections.abc import Callable
from time import time

from accessi_code.extension_api import assistance
from accessi_code.extension_api.catalog import AUTOMATIC_TESTS, BROWSER_RULES, CATALOG, VERSION
from accessi_code.extension_api.snapshot import LIMITS, Node, Snapshot, context_from_snapshot, screenshot_bytes
from accessi_code.models.result import TestResult, TestStatus
from accessi_code.rgaa.default_registry import build_default_registry
from accessi_code.rgaa.registry import TestRegistry
from accessi_code.service.audit_service import AuditService

logger = logging.getLogger(__name__)
Progress = Callable[..., None]
STAGES = ("initialization", "collection", "automatic", "visual", "semantic", "consolidation", "report")
STATUSES = ("compliant", "non_compliant", "not_applicable", "manual_review", "not_tested", "error")
RESULT_STATUS = {
    TestStatus.PASS: "compliant",
    TestStatus.FAIL: "non_compliant",
    TestStatus.NOT_APPLICABLE: "not_applicable",
    TestStatus.NOT_TESTED: "not_tested",
    TestStatus.NEEDS_REVIEW: "manual_review",
    TestStatus.ERROR: "error",
}
# Seuls ces contrôles peuvent établir à eux seuls un résultat positif sur le DOM principal.
POSITIVE_TESTS = frozenset({"2.1.1", "8.3.1", "8.5.1"})
ROOT_TESTS = frozenset({"8.3.1", "8.4.1", "8.5.1"})
HIGH_IMPACT = frozenset({"6.2.1", "11.1.1"})
# La capture fournit des indices de structure, sans permettre de confirmer toutes les interprétations.
PROJECTION_REVIEW_TESTS = frozenset({"5.6.1", "5.6.2", "5.6.3", "5.6.4", "8.10.2", "9.3.1", "9.3.2"})
UNPLANNED_SUMMARIES = frozenset({"Contrôle hors du périmètre de cette analyse.", "Vérification humaine nécessaire."})
METHODS = {(True, True): "hybrid", (True, False): "automatic", (False, True): "ai", (False, False): "manual"}


def _proof(node: Node, details: dict | None = None) -> dict:
    return {
        "ref": node.ref,
        "selector": node.selector,
        "tag": node.tag,
        "text": node.text,
        "attributes": node.attrs,
        "rect": node.rect,
        "details": details or {},
    }


def _finding(
    node: Node,
    message: str,
    *,
    origin="automatic",
    confirmed=False,
    high_impact=False,
    details=None,
    recommendation=None,
    example=None,
) -> dict:
    return {
        "message": message,
        "recommendation": recommendation,
        "example": example,
        "origin": origin,
        "confirmed": confirmed,
        "severity": ("high" if high_impact else "moderate") if confirmed else "review",
        "evidence": _proof(node, details),
    }


def _test_result(test: TestResult, snapshot: Snapshot, nodes: dict[int, Node]) -> dict:
    status = RESULT_STATUS[test.status]
    root = snapshot.nodes[0]
    complete = "truncated" not in snapshot.limitations
    findings = []
    for item in test.findings:
        ref = item.line
        if test.test_id.startswith("3.2.") and item.element.isdecimal():
            ref = int(item.element)
        node = nodes.get(ref)
        if test.test_id in ROOT_TESTS:
            node = root
        if node is None:
            continue
        confirmed = (
            status == "non_compliant"
            and test.test_id not in PROJECTION_REVIEW_TESTS
            and (node.visible or test.test_id in ROOT_TESTS or test.test_id == "2.1.1")
            and (complete or test.test_id in {"2.1.1", "8.4.1"})
        )
        recommendation, _, example = (item.recommendation or "").partition("Exemple : ")
        details = dict(item.evidence)
        if test.test_id.startswith("3.2.") and node.contrast:
            details["mesure"] = node.contrast.model_dump()
        findings.append(
            _finding(
                node,
                item.message,
                confirmed=confirmed,
                high_impact=test.test_id in HIGH_IMPACT,
                details=details,
                recommendation=recommendation.strip() or None,
                example=example or None,
            )
        )
    if test.test_id == "8.3.1" and status == "non_compliant" and complete:
        findings.append(
            _finding(
                root,
                test.summary,
                confirmed=True,
                recommendation="Déclarer la langue par défaut avec lang.",
            )
        )
    if status == "non_compliant" and not any(item["confirmed"] for item in findings):
        status = "manual_review"
    if status in {"compliant", "not_applicable"} and (
        not complete
        or test.test_id not in POSITIVE_TESTS
        or (test.test_id == "8.3.1" and not (root.attrs.get("lang") or root.attrs.get("xml:lang")))
    ):
        status = "manual_review"
    summary = test.summary
    if "text_contrast" in test.metadata.get("missing_capabilities", []):
        summary = "Mesures de contraste du texte indisponibles pour ce contrôle."
    elif test.status == TestStatus.FAIL and test.test_id in PROJECTION_REVIEW_TESTS:
        summary = "Les éléments détectés dans le DOM demandent une vérification complémentaire."
    return {
        "id": test.test_id,
        "status": status,
        "summary": summary,
        "testedElements": test.tested_elements,
        "findings": findings,
    }


def _browser_results(snapshot: Snapshot, nodes: dict[int, Node]) -> list[dict]:
    findings = []
    for check in snapshot.checks:
        test_id, message = BROWSER_RULES[check.rule]
        findings.append(
            _finding(
                nodes[check.ref],
                message,
                origin="browser",
                details={
                    "rule": check.rule,
                    "relatedTest": test_id,
                    **({"attribute": check.attribute} if check.attribute else {}),
                },
                recommendation="Contrôler le nom, le rôle et l’état avec une technologie d’assistance.",
            )
        )
    return findings


def _criterion_status(tests: list[dict], *, has_observations: bool) -> str | None:
    statuses = {test["status"] for test in tests}
    for status in ("non_compliant", "error"):
        if status in statuses:
            return status
    if statuses == {"not_applicable"}:
        return "not_applicable"
    if statuses <= {"not_applicable", "compliant"} and "compliant" in statuses:
        return "compliant"
    if not has_observations and statuses <= {None, "not_tested", "not_applicable"}:
        return "not_tested" if "not_tested" in statuses else None
    return "manual_review"


def summarize_criteria(criteria: list[dict]) -> tuple[dict[str, int], int]:
    counts = Counter()
    for criterion in criteria:
        for test in criterion["tests"]:
            # Compatibilité avec les rapports où les tests non programmés portaient NOT_TESTED.
            if test["status"] == "not_tested" and test["summary"] in UNPLANNED_SUMMARIES:
                test["status"] = None
        status = _criterion_status(criterion["tests"], has_observations=bool(criterion["findings"]))
        criterion["status"] = status
        counts[status] += 1
    return {status: counts[status] for status in STATUSES}, counts[None]


async def run(snapshot: Snapshot, progress: Progress, started: int) -> dict:
    limitations = [
        "Pré-audit du document principal à l’instant de la collecte. Les interactions, autres pages, "
        "états du site et restitutions par les technologies d’assistance demandent une vérification humaine.",
        LIMITS["shadow"],
    ]
    limitations += [LIMITS[key] for key in dict.fromkeys(snapshot.limitations) if key != "shadow"]
    progress("collection", "running", "Préparation des données du document capturé.")
    context, image = await asyncio.gather(
        asyncio.to_thread(context_from_snapshot, snapshot),
        asyncio.to_thread(screenshot_bytes, snapshot.screenshot),
    )
    if snapshot.screenshot and image is None:
        limitations.append(LIMITS["screenshot"])
    nodes = {node.ref: node for node in snapshot.nodes}
    checks = _browser_results(snapshot, nodes)
    registry = TestRegistry([test for test in build_default_registry() if test.test_id in AUTOMATIC_TESTS])
    by_test: dict[str, dict] = {}
    automatic_criteria: set[str] = set()
    confirmed = 0

    async def on_test(done: int, total: int, result: TestResult) -> None:
        nonlocal confirmed
        test = _test_result(result, snapshot, nodes)
        by_test[test["id"]] = test
        if result.status not in {TestStatus.NOT_TESTED, TestStatus.ERROR, TestStatus.NOT_APPLICABLE}:
            automatic_criteria.add(result.criterion_id)
        confirmed += sum(item["confirmed"] for item in test["findings"])
        progress(
            "automatic",
            "running",
            "Contrôles du moteur RGAA.",
            completedTests=done,
            executedTests=sum(t["status"] != "not_tested" for t in by_test.values()),
            totalTests=total,
            evaluatedCriteria=len(automatic_criteria),
            issues=confirmed,
            progress=round(100 * done / total),
        )
        await asyncio.sleep(0)

    progress("automatic", "running", "Contrôles du moteur RGAA.", totalTests=len(registry), progress=0)
    await AuditService(registry).audit(context, on_test)
    extra: dict[str, list[dict]] = defaultdict(list, {"7.1": checks})
    assisted_criteria: set[str] = set()
    for stage, visual in (("visual", True), ("semantic", False)):
        if snapshot.mode == "quick" or (visual and image is None):
            reason = "Mode rapide." if snapshot.mode == "quick" else "Capture du viewport indisponible ou désactivée."
            progress(stage, "skipped", reason)
            continue
        supplied = assistance.candidates(snapshot, visual=visual)
        if not supplied:
            progress(stage, "skipped", "Aucun élément pertinent dans les données collectées.")
            continue
        name = "Qwen3-VL" if visual else "Gemma"
        progress(stage, "running", f"Analyse par {name}. La durée dépend du modèle.")
        try:
            async with asyncio.timeout(110):
                observations = await assistance.analyze(snapshot, supplied, image if visual else None)
        except Exception as error:
            logger.info("Étape IA %s indisponible (%s)", stage, type(error).__name__)
            if isinstance(error, TimeoutError):
                reason = f"{name} n’a pas répondu dans le délai. Vérification humaine nécessaire."
            elif isinstance(error, ValueError):
                reason = f"{name} a renvoyé une réponse invalide. Vérification humaine nécessaire."
            else:
                reason = f"{name} indisponible. Vérification humaine nécessaire."
            progress(stage, "error", reason)
            limitations.append(reason)
            continue
        assisted_criteria.update(assistance.SIGNALS[item.signal][0] for item in supplied)
        for item in observations:
            criterion_id, message = assistance.SIGNALS[item.signal]
            extra[criterion_id].append(
                _finding(
                    item.node,
                    message,
                    origin=stage,
                    details={"excerpt": item.evidence},
                    recommendation=message,
                )
            )
        progress(stage, "done", f"{len(observations)} observation(s) à vérifier.")

    progress("consolidation", "running", "Rapprochement des résultats et du catalogue officiel.")
    criteria = []
    theme_rows = []
    for theme in CATALOG["themes"]:
        theme_rows.append({key: theme[key] for key in ("id", "title")})
        for descriptor in theme["criteria"]:
            tests = []
            for official in descriptor["tests"]:
                result = by_test.get(
                    official["id"],
                    {
                        "id": official["id"],
                        "status": None,
                        "summary": "Contrôle hors du périmètre de cette analyse.",
                        "testedElements": 0,
                        "findings": [],
                    },
                )
                tests.append({**result, "conditions": official["conditions"]})
            criterion_id = descriptor["id"]
            evidence = [finding for test in tests for finding in test["findings"]] + extra[criterion_id]
            evaluated = criterion_id in automatic_criteria
            browser_observation = bool(checks) and criterion_id == "7.1"
            criteria.append(
                {
                    **descriptor,
                    "tests": tests,
                    "findings": evidence,
                    "evaluated": evaluated,
                    "evaluationMethod": METHODS[evaluated or browser_observation, criterion_id in assisted_criteria],
                    "recommendations": list(
                        dict.fromkeys(item["recommendation"] for item in evidence if item["recommendation"])
                    ),
                }
            )
    summary, out_of_scope = summarize_criteria(criteria)
    progress("report", "running", "Enregistrement du rapport.")
    return {
        "id": str(snapshot.id),
        "url": snapshot.url,
        "title": snapshot.title,
        "version": VERSION,
        "mode": snapshot.mode,
        "startedAt": started,
        "finishedAt": int(time() * 1000),
        "limitations": limitations,
        "themes": theme_rows,
        "criteria": criteria,
        "screenshot": "data:image/jpeg;base64," + base64.b64encode(image).decode() if image else None,
        "summary": summary,
        "outOfScopeCriteria": out_of_scope,
        "totalCriteria": len(criteria),
        "evaluatedCriteria": len(automatic_criteria),
        "issues": confirmed,
        "totalTests": len(by_test),
        "executedTests": sum(t["status"] != "not_tested" for t in by_test.values()),
    }
