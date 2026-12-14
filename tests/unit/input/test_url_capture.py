"""Capture d'une page à partir de son lien : adresses, chemins locaux, réécriture du HTML."""

import functools
import http.server
import threading
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from accessi_code.input.url_capture import (
    CSP_CONTENT,
    SiteCaptureError,
    capture_site,
    internal_page_links,
    inventory_is_complete,
    network_error_message,
    normalize_url,
    page_key,
    relative_link,
    resource_key,
    resource_urls,
    rewrite_page,
)

SITE_CONFORME = Path(__file__).resolve().parents[3] / "test_files" / "site_conforme"


# --- Adresses -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://Exemple.fr", "https://exemple.fr/"),
        ("exemple.fr/contact?x=1", "https://exemple.fr/contact?x=1"),
        ("  http://exemple.fr/a#ancre ", "http://exemple.fr/a"),
        ("localhost:8000", "http://localhost:8000/"),
        ("127.0.0.1:8765/page.html", "http://127.0.0.1:8765/page.html"),
    ],
)
def test_normalize_url(raw, expected):
    """Verify the normalize URL scenario.

    Args:
        raw: Scenario value for raw.
        expected: Expected output or verdict for this scenario.
    """
    assert normalize_url(raw) == expected


@pytest.mark.parametrize(
    "raw", ["", "   ", "ftp://exemple.fr", "file:///C:/site/index.html", "mailto:a@b.fr", "https://"]
)
def test_normalize_url_rejects(raw):
    """Verify that normalize URL rejects.

    Args:
        raw: Scenario value for raw.
    """
    with pytest.raises(SiteCaptureError):
        normalize_url(raw)


@pytest.mark.parametrize(
    ("url", "key"),
    [
        ("https://exemple.fr/", "index.html"),
        ("https://exemple.fr/index.html", "index.html"),
        ("https://exemple.fr/contact/", "contact/index.html"),
        ("https://exemple.fr/contact", "contact/index.html"),
        ("https://exemple.fr/a-propos.html", "a-propos.html"),
        ("https://exemple.fr/page.php", "page.php.html"),
        ("https://exemple.fr/d%C3%A9mo/page%201.html", "d_mo/page_1.html"),
        ("https://exemple.fr/../../etc/passwd", "etc/passwd/index.html"),
    ],
)
def test_page_key(url, key):
    """Verify the page key scenario.

    Args:
        url: Scenario value for URL.
        key: Scenario value for key.
    """
    assert page_key(url) == key


def test_page_key_distinguishes_queries():
    """Verify the page key distinguishes queries scenario."""
    first = page_key("https://exemple.fr/liste?page=1")
    second = page_key("https://exemple.fr/liste?page=2")
    assert first != second
    assert first.startswith("liste/index-") and first.endswith(".html")


def test_resource_key():
    """Verify the resource key scenario."""
    origin = "https://exemple.fr"
    assert resource_key("https://exemple.fr/css/style.css", origin) == "css/style.css"
    assert resource_key("https://exemple.fr/image", origin, "image/png") == "image.png"
    assert resource_key("https://cdn.net/lib/a.css", origin) == "_externe/cdn.net/lib/a.css"


def test_relative_link():
    """Verify the relative link scenario."""
    assert relative_link("index.html", "css/style.css") == "css/style.css"
    assert relative_link("contact/index.html", "css/style.css") == "../css/style.css"
    assert relative_link("contact/index.html", "contact/index.html") == "index.html"


def test_network_error_message():
    """Verify the network error message scenario."""
    error = Exception("net::ERR_NAME_NOT_RESOLVED at https://inconnu.invalid/")
    assert "Adresse introuvable" in network_error_message("https://inconnu.invalid/", error)


# --- Lecture du HTML rendu -------------------------------------------------------

PAGE = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Accueil</title>
<link rel="stylesheet" href="/css/style.css"><link rel="icon" href="favicon.ico">
<script src="app.js"></script></head>
<body>
<nav><a href="/contact">Contact</a> <a href="#contenu">Aller au contenu</a></nav>
<main id="contenu">
  <a href="https://exemple.fr/a-propos.html#equipe">Équipe</a>
  <a href="https://autre-site.fr/">Partenaire</a>
  <a href="/guide.pdf">Guide PDF</a>
  <a href="mailto:contact@exemple.fr">Écrire</a>
  <img src="images/logo.png" alt="Logo" srcset="images/logo.png 1x, images/logo@2x.png 2x">
  <img src="data:image/png;base64,AAAA" alt="">
  <input type="image" src="envoyer.png" alt="Envoyer">
  <video src="film.mp4"><track kind="captions" src="sous-titres.vtt"></video>
</main>
<footer><a href="/">Accueil</a></footer>
</body></html>"""

URL = "https://exemple.fr/"


def test_internal_page_links_navigation_first_without_duplicates():
    """Verify the internal page links navigation first without duplicates scenario."""
    links = internal_page_links(BeautifulSoup(PAGE, "html.parser"), URL)
    assert links == ["https://exemple.fr/contact", "https://exemple.fr/a-propos.html"]


def test_resource_urls_only_downloadable_resources():
    """Verify the resource urls only downloadable resources scenario."""
    urls = resource_urls(BeautifulSoup(PAGE, "html.parser"), URL)
    assert urls == [
        "https://exemple.fr/css/style.css",
        "https://exemple.fr/images/logo.png",
        "https://exemple.fr/envoyer.png",
        "https://exemple.fr/sous-titres.vtt",
    ]


def test_base_tag_is_used_to_resolve_links():
    """Verify that base tag is used to resolve links."""
    html = '<html><head><base href="https://exemple.fr/docs/"></head><body><a href="page.html">P</a></body></html>'
    assert internal_page_links(BeautifulSoup(html, "html.parser"), URL) == ["https://exemple.fr/docs/page.html"]


# --- Réécriture --------------------------------------------------------------------


def rewritten(key: str = "index.html", page_url: str = URL) -> BeautifulSoup:
    """Provide the rewritten fixture or helper used by this scenario.

    Args:
        key: Scenario value for key.
        page_url: Scenario value for page URL.

    Returns:
        The result or test double prepared for the scenario.
    """
    resources = {
        "https://exemple.fr/css/style.css": "css/style.css",
        "https://exemple.fr/images/logo.png": "images/logo.png",
    }
    pages = {
        "https://exemple.fr/": "index.html",
        "https://exemple.fr/contact": "contact/index.html",
    }
    return BeautifulSoup(rewrite_page(PAGE, page_url, key, resources, pages), "html.parser")


def test_rewrite_points_to_local_copies():
    """Verify the rewrite points to local copies scenario."""
    soup = rewritten()
    assert soup.find("link", rel="stylesheet")["href"] == "css/style.css"
    assert soup.find("img", alt="Logo")["src"] == "images/logo.png"
    assert soup.find("a", string="Contact")["href"] == "contact/index.html"


def test_rewrite_makes_other_addresses_absolute():
    """Verify the rewrite makes other addresses absolute scenario."""
    soup = rewritten()
    assert soup.find("script")["src"] == "https://exemple.fr/app.js"
    assert soup.find("video")["src"] == "https://exemple.fr/film.mp4"
    assert soup.find("a", string="Guide PDF")["href"] == "https://exemple.fr/guide.pdf"
    assert soup.find("a", string="Équipe")["href"] == "https://exemple.fr/a-propos.html#equipe"
    assert soup.find("input")["src"] == "https://exemple.fr/envoyer.png"  # non téléchargée
    assert soup.find("img", alt="Logo")["srcset"].startswith("https://exemple.fr/images/logo.png 1x")


def test_rewrite_keeps_anchors_and_special_links():
    """Verify that rewrite keeps anchors and special links."""
    soup = rewritten()
    assert soup.find("a", string="Aller au contenu")["href"] == "#contenu"
    assert soup.find("a", string="Écrire")["href"] == "mailto:contact@exemple.fr"
    assert soup.find("a", string="Accueil")["href"] == "index.html"
    assert soup.find("img", alt="")["src"].startswith("data:")


def test_rewrite_from_a_subdirectory_page():
    """Verify the rewrite from a subdirectory page scenario."""
    soup = rewritten("contact/index.html", "https://exemple.fr/contact")
    assert soup.find("link", rel="stylesheet")["href"] == "../css/style.css"
    assert soup.find("a", string="Contact")["href"] == "index.html"
    assert soup.find("a", string="Accueil")["href"] == "../index.html"


def test_rewrite_blocks_scripts_after_charset_and_keeps_doctype():
    """Verify that rewrite blocks scripts after charset and keeps doctype."""
    html = rewrite_page(PAGE, URL, "index.html", {}, {})
    assert html.startswith("<!DOCTYPE html>")
    metas = BeautifulSoup(html, "html.parser").head.find_all("meta")
    assert metas[0].get("charset") == "utf-8"
    assert metas[1]["http-equiv"] == "Content-Security-Policy"
    assert metas[1]["content"] == CSP_CONTENT


def test_rewrite_removes_base_tag():
    """Verify that rewrite removes base tag."""
    html = '<html><head><base href="https://exemple.fr/docs/"></head><body><a href="page.html">P</a></body></html>'
    soup = BeautifulSoup(rewrite_page(html, URL, "index.html", {}, {}), "html.parser")
    assert soup.find("base") is None
    assert soup.find("a")["href"] == "https://exemple.fr/docs/page.html"


def test_inventory_is_complete():
    """Verify that inventory is complete."""
    pages = {
        "https://exemple.fr/": '<a href="/contact">Contact</a>',
        "https://exemple.fr/contact": '<a href="/">Accueil</a>',
    }
    assert inventory_is_complete(pages, set(pages)) is True
    pages["https://exemple.fr/contact"] += '<a href="/plan">Plan</a>'
    assert inventory_is_complete(pages, set(pages)) is False


# --- Capture réelle d'un site servi en local -----------------------------------------


@pytest.fixture
def local_site():
    """Provide the local site fixture or helper used by this scenario.

    Yields:
        The fixture resource for the duration of the scenario.
    """
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler,
        directory=str(SITE_CONFORME),
    )
    handler.log_message = lambda *args: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/"
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.asyncio
async def test_capture_site_conforme_served_locally(local_site, tmp_path):
    """Verify the capture site conforme served locally scenario.

    Args:
        local_site: Local test server serving the scenario pages and assets.
        tmp_path: Per-test temporary directory for input and output files.
    """
    try:
        capture = await capture_site(local_site, tmp_path)
    except SiteCaptureError as error:
        if "navigateur" in str(error):
            pytest.skip("Aucun navigateur disponible pour Playwright.")
        raise

    assert capture.url == local_site
    assert capture.main_page == capture.root / "index.html"
    assert set(capture.page_urls) == {"index.html", "a-propos.html", "plan-du-site.html"}
    assert capture.inventory_complete is True
    names = {path.relative_to(capture.root).as_posix() for path in capture.files}
    assert {"style.css", "logo.png", "description.txt", "sous-titres.vtt"} <= names
    assert [path.name for path in capture.screenshots] == ["premier-ecran.png", "page-entiere.png"]
    assert all(path.stat().st_size > 0 for path in capture.screenshots)

    home = BeautifulSoup((capture.root / "index.html").read_text(encoding="utf-8"), "html.parser")
    assert home.find("link", rel="stylesheet")["href"] == "style.css"
    assert home.find("a", string="Plan du site")["href"] == "plan-du-site.html"


@pytest.mark.asyncio
async def test_capture_missing_page_reports_http_error(local_site, tmp_path):
    """Verify that capture missing page reports HTTP error.

    Args:
        local_site: Local test server serving the scenario pages and assets.
        tmp_path: Per-test temporary directory for input and output files.
    """
    try:
        await capture_site(local_site + "absente.html", tmp_path)
    except SiteCaptureError as error:
        if "navigateur" in str(error):
            pytest.skip("Aucun navigateur disponible pour Playwright.")
        assert "erreur HTTP 404" in str(error)
    else:
        pytest.fail("Une page absente doit être signalée.")
