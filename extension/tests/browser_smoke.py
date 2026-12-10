"""Vérification d’intégration de l’extension dépaquetée dans Chromium."""

import asyncio
import json
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from aiohttp import web
from playwright.async_api import Page, async_playwright

EXTENSION = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXTENSION.parent / "src"))

from accessi_code.extension_api import assistance  # noqa: E402
from accessi_code.extension_api.__main__ import create_app  # noqa: E402


def prepare_test_build(build: Path, workdir: Path) -> Path:
    assert (build / "manifest.json").is_file(), "Construire l’extension avant ce test."
    # Le navigateur headless ne peut pas valider le dialogue de permission d’hôte.
    # Le build testé reste identique, avec le seul hôte de la fixture préautorisé.
    destination = workdir / "extension"
    shutil.copytree(build, destination)
    manifest_path = destination / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["host_permissions"] = ["http://127.0.0.1/*"]
    manifest["optional_host_permissions"].remove("http://127.0.0.1/*")
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return destination


async def serve(app: web.Application) -> tuple[web.AppRunner, str]:
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    return runner, f"http://127.0.0.1:{runner.addresses[0][1]}"


async def check_accessibility(page: Page):
    source = (EXTENSION / "node_modules" / "axe-core" / "axe.min.js").read_text(encoding="utf-8")
    await page.evaluate(source)
    violations = await page.evaluate(
        """async () => (await axe.run({runOnly: {type: 'tag',
        values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']}})).violations
        .map(rule => [rule.id, rule.nodes.map(node => node.target)])"""
    )
    assert not violations, (page.url, violations)


async def start_analysis(page: Page, target: Page, mode: str) -> str:
    result = await page.evaluate(
        """async ([url, mode]) => {
        const tabs = await chrome.tabs.query({});
        const tab = tabs.find(item => item.url === url);
        return chrome.runtime.sendMessage({type:'start', tabId:tab.id, mode});
        }""",
        [target.url, mode],
    )
    assert result["ok"], result
    return result["data"]


async def wait_for_job(page: Page, analysis_id: str, phase: str):
    observed = await page.evaluate(
        """async ([id, phase]) => {
        const key = 'analysis:' + id;
        for (let attempt = 0; attempt < 120; attempt++) {
          const item = (await chrome.storage.local.get(key))[key];
          if (phase === 'connection' ? item?.connection
              : item?.job.stage === phase && item.job.status === 'running') return true;
          if (item?.job.status === 'failed') throw new Error(item.job.message);
          await new Promise(resolve => setTimeout(resolve, 100));
        }
        return false;
        }""",
        [analysis_id, phase],
    )
    assert observed, f"État attendu absent : {phase}"


async def run(browser_path: Path | None = None):
    build = EXTENSION / ".output" / "chrome-mv3"
    with tempfile.TemporaryDirectory(prefix="accessicode-browser-") as workdir:
        test_build = prepare_test_build(build, Path(workdir))
        available = asyncio.Event()
        available.set()

        @web.middleware
        async def disconnect(request, handler):
            if not available.is_set():
                return web.json_response({"message": "Connexion de test interrompue."}, status=503)
            return await handler(request)

        app = create_app(Path(workdir) / "reports.sqlite3")
        app.middlewares.insert(0, disconnect)
        backend, address = await serve(app)
        site = web.Application()
        site.router.add_static("/", EXTENSION / "tests" / "fixtures")
        samples, fixture_url = await serve(site)
        try:
            async with async_playwright() as playwright:
                context = await playwright.chromium.launch_persistent_context(
                    str(Path(workdir) / "profile"),
                    channel="chromium" if browser_path is None else None,
                    executable_path=browser_path,
                    headless=True,
                    args=[f"--disable-extensions-except={test_build}", f"--load-extension={test_build}"],
                )
                worker = (
                    context.service_workers[0]
                    if context.service_workers
                    else await context.wait_for_event("serviceworker")
                )
                extension_url = worker.url.rsplit("/", 1)[0]
                options = await context.new_page()
                options.on("pageerror", lambda error: print(f"Erreur UI : {error}", flush=True))
                await options.goto(f"{extension_url}/options.html")
                await options.get_by_label("URL du backend").fill(address)
                await options.get_by_role("button", name="Enregistrer").click()
                try:
                    await options.get_by_text("Backend connecté", exact=False).wait_for(timeout=10_000)
                except Exception:
                    print(await options.locator("main").inner_text(), flush=True)
                    raise
                await check_accessibility(options)
                popup = await context.new_page()
                await popup.goto(f"{extension_url}/popup.html")
                await popup.get_by_text("Backend connecté", exact=False).wait_for()
                await check_accessibility(popup)
                target = await context.new_page()
                await target.goto(f"{fixture_url}/non-conforme.html?private=token")
                await target.bring_to_front()
                analysis_id = await start_analysis(popup, target, "quick")
                await popup.close()
                await options.bring_to_front()
                report_url = f"{extension_url}/report.html?id={analysis_id}"
                report_page = next((tab for tab in context.pages if tab.url == report_url), None)
                if report_page is None:
                    report_page = await context.wait_for_event("page", timeout=45_000)
                await report_page.get_by_role("heading", name="Commandes de démonstration").wait_for()
                assert report_page.url == report_url
                assert await report_page.get_by_text("106 critère(s) affiché(s)").count() == 1
                report = await report_page.evaluate(
                    "id => chrome.runtime.sendMessage({type:'report', id}).then(reply => reply.data)", analysis_id
                )
                assert "private=token" not in report["url"]
                assert len(report["criteria"]) == 106
                assert report["outOfScopeCriteria"] > 0
                assert await report_page.locator("dt").filter(has_text="Hors périmètre").count() == 1
                assert report["summary"]["non_compliant"] > 0
                assert any(
                    finding["origin"] == "browser" for result in report["criteria"] for finding in result["findings"]
                )
                assert "EXAMPLE_PRIVATE" not in str(report)
                await check_accessibility(report_page)
                await report_page.get_by_label("Identifiant RGAA").fill("3.2")
                await report_page.locator("summary .theme-title").filter(has_text="Couleurs").click()
                await report_page.locator(".criterion > summary").filter(has_text="3.2 ·").click()
                await report_page.get_by_role("button", name="Localiser sur la page").first.click()
                await target.locator("[data-accessicode-overlay]").wait_for(state="attached")
                await report_page.get_by_role("button", name="Effacer les annotations").click()
                await target.locator("[data-accessicode-overlay]").wait_for(state="detached")
                await report_page.evaluate("id => chrome.runtime.sendMessage({type:'refresh', id})", analysis_id)
                assert len([tab for tab in context.pages if tab.url == report_url]) == 1
                history = await context.new_page()
                await history.goto(f"{extension_url}/analyses.html")
                await history.get_by_text("Commandes de démonstration").wait_for()
                await check_accessibility(history)
                await verify_recovery(history, fixture_url, extension_url, available)
                await context.close()
        finally:
            await samples.cleanup()
            await backend.cleanup()
    print("Chromium : collecte, localisation, reprise du worker, reconnexion, ouverture unique et axe validés.")


async def verify_recovery(extension_page: Page, fixture_url: str, extension_url: str, available: asyncio.Event):
    browser = extension_page.context
    target = await browser.new_page()
    await target.goto(f"{fixture_url}/conforme.html")
    release = asyncio.Event()

    async def delayed_model(*_):
        await release.wait()
        return []

    with patch.object(assistance, "analyze", delayed_model):
        analysis_id = await start_analysis(extension_page, target, "full")
        await wait_for_job(extension_page, analysis_id, "semantic")
        available.clear()
        session = await browser.new_cdp_session(extension_page)
        targets = await session.send("Target.getTargets")
        worker = next(
            info
            for info in targets["targetInfos"]
            if info["type"] == "service_worker" and info["url"].startswith(extension_url)
        )
        await session.send("Target.closeTarget", {"targetId": worker["targetId"]})
        await extension_page.evaluate("id => chrome.runtime.sendMessage({type:'refresh', id})", analysis_id)
        await wait_for_job(extension_page, analysis_id, "connection")
        try:
            async with browser.expect_page(timeout=15_000) as opened:
                available.set()
                release.set()
                reply = await extension_page.evaluate(
                    "id => chrome.runtime.sendMessage({type:'refresh', id})", analysis_id
                )
                assert reply["ok"], reply
        except Exception:
            entry = await extension_page.evaluate(
                "async id => (await chrome.storage.local.get('analysis:' + id))['analysis:' + id]", analysis_id
            )
            print("Reprise :", entry["job"]["status"], entry["job"]["message"], entry.get("connection"), flush=True)
            raise
        report_page = await opened.value
        await report_page.get_by_role("heading", name="État des commandes").wait_for()
        report = await report_page.evaluate(
            "id => chrome.runtime.sendMessage({type:'report', id}).then(reply => reply.data)", analysis_id
        )
        assert report["summary"]["non_compliant"] == 0


def firefox_scenario(test_build: Path, address: str, fixture: str, binary: Path | None):
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.firefox.options import Options
    from selenium.webdriver.firefox.service import Service
    from selenium.webdriver.support.ui import WebDriverWait

    options = Options()
    options.add_argument("-headless")
    if binary:
        options.binary_location = str(binary)
    with webdriver.Firefox(options=options, service=Service(service_args=["--allow-system-access"])) as driver:
        addon = driver.install_web_extension(str(test_build), permanent=False)
        with driver.context(driver.CONTEXT_CHROME):
            root = driver.execute_script("return WebExtensionPolicy.getByID(arguments[0]).getURL('')", addon.id)
        driver.get(root + "options.html")
        base = driver.current_window_handle
        url = driver.find_element(By.CSS_SELECTOR, "input[type=url]")
        url.clear()
        url.send_keys(address)
        driver.find_element(By.CSS_SELECTOR, "button[type=submit]").click()
        waiter = WebDriverWait(driver, 30)
        waiter.until(lambda browser: "Backend connecté" in browser.find_element(By.TAG_NAME, "main").text)
        driver.switch_to.new_window("tab")
        driver.get(fixture)
        driver.switch_to.window(base)
        result = driver.execute_async_script(
            """const [url, reply] = arguments;
            browser.tabs.query({}).then(tabs => browser.runtime.sendMessage(
              {type:'start', tabId:tabs.find(tab => tab.url === url).id, mode:'quick'})).then(reply);""",
            fixture,
        )
        assert result["ok"], result
        analysis_id = result["data"]
        report_url = root + f"report.html?id={analysis_id}"
        waiter.until(lambda browser: len(browser.window_handles) == 3)
        report = None
        for handle in driver.window_handles:
            driver.switch_to.window(handle)
            if driver.current_url == report_url:
                report = driver.execute_async_script(
                    """const [id, reply] = arguments;
                    browser.runtime.sendMessage({type:'report', id}).then(reply);""",
                    analysis_id,
                )
                break
        assert report and report["ok"], report
        assert report["data"]["totalCriteria"] == 106
        assert report["data"]["summary"]["non_compliant"] > 0


async def run_firefox(binary: Path | None):
    build = EXTENSION / ".output" / "firefox-mv3"
    with tempfile.TemporaryDirectory(prefix="accessicode-firefox-") as workdir:
        test_build = prepare_test_build(build, Path(workdir))
        backend, address = await serve(create_app(Path(workdir) / "reports.sqlite3"))
        site = web.Application()
        site.router.add_static("/", EXTENSION / "tests" / "fixtures")
        samples, fixture_url = await serve(site)
        try:
            await asyncio.to_thread(firefox_scenario, test_build, address, f"{fixture_url}/non-conforme.html", binary)
        finally:
            await samples.cleanup()
            await backend.cleanup()
    print("Firefox : installation temporaire, collecte, audit et ouverture du rapport validés.")


if __name__ == "__main__":
    args = sys.argv[1:]
    firefox = "--firefox" in args
    paths = [Path(arg) for arg in args if arg != "--firefox"]
    binary = paths[0] if paths else None
    asyncio.run(run_firefox(binary) if firefox else run(binary))
