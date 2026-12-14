"""
Capture d'une page web à partir de son lien, pour l'auditer comme des fichiers importés.

Un navigateur (Playwright) ouvre la page et attend la fin de son chargement :
le HTML enregistré est celui du rendu, après exécution du JavaScript. Les
feuilles de style, les images et les fichiers associés (sous-titres,
descriptions détaillées) sont téléchargés à côté, en reproduisant les chemins
du site, et le HTML est réécrit pour pointer vers ces copies locales.

Quelques pages internes liées depuis la page (navigation d'abord) sont
capturées de la même façon, pour les critères qui comparent plusieurs pages.

Les scripts ne sont pas téléchargés : leurs adresses deviennent absolues et
une règle CSP (``script-src 'none'``) empêche de les exécuter une seconde fois
lors de l'analyse du rendu local, dont le DOM est déjà le résultat.

Les fonctions de calcul des chemins et de réécriture du HTML n'utilisent pas
le navigateur : elles sont testables sans réseau.
"""

from __future__ import annotations

import hashlib
import mimetypes
import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup, Tag

# Pages : extensions d'une adresse qui désigne une page HTML (ou un script serveur).
PAGE_SUFFIXES = frozenset({"", ".html", ".htm", ".xhtml", ".php", ".asp", ".aspx", ".jsp", ".cfm", ".shtml"})
HTML_SUFFIXES = frozenset({".html", ".htm"})

# Ressources téléchargées : (balise, attribut, condition éventuelle sur la balise).
DOWNLOADED_RESOURCES = (
    ("link", "href"),  # feuilles de style (filtrées par rel)
    ("img", "src"),
    ("img", "longdesc"),
    ("input", "src"),  # bouton image
    ("track", "src"),  # sous-titres
    ("video", "poster"),
)

# Adresses rendues absolues sans téléchargement (scripts, médias, cadres, documents).
ABSOLUTE_ONLY = (
    ("script", "src"),
    ("iframe", "src"),
    ("frame", "src"),
    ("object", "data"),
    ("embed", "src"),
    ("audio", "src"),
    ("video", "src"),
    ("source", "src"),
    ("form", "action"),
    ("blockquote", "cite"),
    ("q", "cite"),
    ("del", "cite"),
    ("ins", "cite"),
)

SRCSET_TAGS = ("img", "source")

# Empêche la réexécution des scripts lors du rendu local de la capture.
CSP_CONTENT = "script-src 'none'"

_UNSAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


class SiteCaptureError(Exception):
    """La page n'a pas pu être capturée. Le message est destiné à l'utilisateur."""


@dataclass(frozen=True, slots=True)
class CaptureLimits:
    """Bornes de la capture, pour garder un audit rapide et sans surprise."""

    max_pages: int = 4  # page saisie comprise
    max_resources: int = 150
    max_resource_bytes: int = 15 * 1024 * 1024
    max_total_bytes: int = 60 * 1024 * 1024
    page_timeout_ms: int = 30_000
    resource_timeout_ms: int = 15_000
    viewport_width: int = 1280
    viewport_height: int = 800
    # Hauteur maximale de la capture pleine page (en pixels CSS).
    screenshot_max_height: int = 8000


@dataclass(slots=True)
class CapturedPage:
    """Page enregistrée : adresse d'origine et chemin dans le dossier de capture."""

    url: str
    key: str


@dataclass(slots=True)
class SiteCapture:
    """Résultat d'une capture, prêt à être passé à l'AuditContextBuilder (mode site)."""

    url: str
    root: Path
    main_page: Path
    pages: list[CapturedPage] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)
    screenshots: list[Path] = field(default_factory=list)
    # Toutes les pages internes liées depuis les pages capturées ont été capturées.
    inventory_complete: bool = False
    notices: list[str] = field(default_factory=list)

    @property
    def page_urls(self) -> dict[str, str]:
        """Associe chaque clé de page enregistrée à son adresse d’origine.

        Returns:
            Dictionnaire associant les clés des pages aux URL d’origine.
        """
        return {page.key: page.url for page in self.pages}


# ----------------------------------------------------------------------
# Adresses
# ----------------------------------------------------------------------


def normalize_url(raw: str) -> str:
    """
    Adresse http(s) complète à partir de la saisie (« exemple.fr » → « https://exemple.fr/ »).

    Raises:
        SiteCaptureError: adresse vide, schéma non pris en charge ou nom d'hôte absent.
    """
    value = (raw or "").strip()
    if not value:
        raise SiteCaptureError("Saisissez l'adresse de la page à auditer.")
    if "://" not in value:
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", value) and not re.match(r"^[^:/]+:\d", value):
            raise SiteCaptureError("Seuls les liens http:// et https:// peuvent être audités.")
        value = value.lstrip("/")
        host = urlsplit("//" + value).hostname or ""
        # Serveur local (localhost, adresse IP) : rarement en https.
        local = host == "localhost" or re.fullmatch(r"[\d.]+|\[?[0-9a-fA-F:]+\]?", host) is not None
        value = ("http://" if local else "https://") + value
    parts = urlsplit(value)
    if parts.scheme.lower() not in {"http", "https"}:
        raise SiteCaptureError("Seuls les liens http:// et https:// peuvent être audités.")
    if not parts.hostname:
        raise SiteCaptureError(f"Le lien « {raw.strip()} » n'est pas une adresse web valide.")
    path = parts.path or "/"
    query = f"?{parts.query}" if parts.query else ""
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}{path}{query}"


def origin_of(url: str) -> str:
    """Extrait le protocole et l’hôte utilisés pour comparer les origines.

    Args:
        url: Adresse de la page ou de la ressource.
    """
    parts = urlsplit(url)
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}"


def without_fragment(url: str) -> str:
    """Retire l’ancre d’une URL en conservant le reste de l’adresse.

    Args:
        url: Adresse de la page ou de la ressource.

    Returns:
        Adresse d’origine sans son fragment.
    """
    return urldefrag(url)[0]


def is_page_url(url: str) -> bool:
    """Vrai si l'adresse désigne probablement une page (et non une image, un PDF…)."""
    parts = urlsplit(url)
    if parts.scheme.lower() not in {"http", "https"}:
        return False
    return PurePosixPath(unquote(parts.path)).suffix.lower() in PAGE_SUFFIXES


def _safe_segments(path: str) -> list[str]:
    """Transforme les segments d’un chemin URL en noms utilisables localement.

    Args:
        path: Chemin du fichier ou dossier concerné.

    Returns:
        Liste des chaînes qui correspondent aux données soumises.
    """
    segments = []
    for segment in path.split("/"):
        if segment in {"", ".", ".."}:
            continue
        cleaned = _UNSAFE_CHARS.sub("_", segment).strip("._") or "_"
        segments.append(cleaned[:100])
    return segments


def _with_query_hash(key: str, query: str) -> str:
    """Distingue les variantes d’un même chemin à l’aide d’une empreinte de la requête.

    Args:
        key: Clé qui identifie l’entrée.
        query: Texte associé à « query ».

    Returns:
        Texte prêt à être utilisé par l’appelant.
    """
    if not query:
        return key
    digest = hashlib.sha1(query.encode("utf-8")).hexdigest()[:8]
    directory, _, name = key.rpartition("/")
    stem, dot, suffix = name.rpartition(".")
    name = f"{stem}-{digest}.{suffix}" if dot else f"{name}-{digest}"
    return f"{directory}/{name}" if directory else name


def page_key(url: str) -> str:
    """
    Chemin local d'une page, reproduisant celui du site.

    « / » → index.html ; « /contact/ » et « /contact » → contact/index.html ;
    « /a-propos.html » → a-propos.html ; « /page.php » → page.php.html.
    """
    parts = urlsplit(url)
    path = unquote(parts.path) or "/"
    suffix = PurePosixPath(path).suffix.lower()
    segments = _safe_segments(path)
    if path.endswith("/") or not segments:
        segments.append("index.html")
    elif suffix in HTML_SUFFIXES:
        pass
    elif not suffix:
        segments.append("index.html")
    else:
        segments[-1] = segments[-1] + ".html"
    return _with_query_hash("/".join(segments), parts.query)


def resource_key(url: str, page_origin: str, content_type: str | None = None) -> str:
    """
    Chemin local d'une ressource : celui du site, préfixé par « _externe/<hôte> »
    si elle vient d'un autre site. L'extension manquante est déduite du type.
    """
    parts = urlsplit(url)
    segments = _safe_segments(unquote(parts.path)) or ["ressource"]
    if not PurePosixPath(segments[-1]).suffix:
        extension = None
        if content_type:
            extension = mimetypes.guess_extension(content_type.split(";")[0].strip().lower())
        segments[-1] += extension or ".bin"
    if origin_of(url) != page_origin:
        host = _UNSAFE_CHARS.sub("_", parts.hostname or "hote")
        segments = ["_externe", host, *segments]
    return _with_query_hash("/".join(segments), parts.query)


def relative_link(from_key: str, to_key: str) -> str:
    """Lien relatif d'un fichier de la capture vers un autre."""
    start = posixpath.dirname(from_key) or "."
    return posixpath.relpath(to_key, start=start)


# ----------------------------------------------------------------------
# Lecture du HTML rendu
# ----------------------------------------------------------------------


def document_base(soup: BeautifulSoup, page_url: str) -> str:
    """Adresse de base des liens relatifs (balise <base> comprise)."""
    base = soup.find("base", href=True)
    if isinstance(base, Tag):
        return urljoin(page_url, str(base.get("href")).strip())
    return page_url


def _is_stylesheet(tag: Tag) -> bool:
    """Vérifie si la balise déclare une feuille de style.

    Args:
        tag: Balise HTML à examiner.

    Returns:
        Vrai si la condition décrite est satisfaite, faux sinon.
    """
    rel = tag.get("rel") or []
    values = rel if isinstance(rel, list) else str(rel).split()
    return "stylesheet" in {value.lower() for value in values}


def _downloadable(tag: Tag, attribute: str) -> bool:
    """Vérifie si la ressource déclarée par l’attribut peut être téléchargée.

    Args:
        tag: Balise HTML à examiner.
        attribute: Nom de l’attribut HTML à consulter.

    Returns:
        Vrai si la condition décrite est satisfaite, faux sinon.
    """
    if tag.name == "link":
        return _is_stylesheet(tag)
    if tag.name == "input":
        return str(tag.get("type") or "").lower() == "image"
    return True


def resource_urls(soup: BeautifulSoup, page_url: str) -> list[str]:
    """Adresses absolues des ressources à télécharger, dans l'ordre du document, sans doublon."""
    base = document_base(soup, page_url)
    urls: list[str] = []
    for name, attribute in DOWNLOADED_RESOURCES:
        for tag in soup.find_all(name):
            value = str(tag.get(attribute) or "").strip()
            if not value or value.startswith(("data:", "javascript:", "#")) or not _downloadable(tag, attribute):
                continue
            absolute = without_fragment(urljoin(base, value))
            if urlsplit(absolute).scheme in {"http", "https"} and absolute not in urls:
                urls.append(absolute)
    return urls


def internal_page_links(soup: BeautifulSoup, page_url: str) -> list[str]:
    """
    Pages du même site liées depuis la page, sans doublon, la navigation d'abord
    (nav, header, footer), puis le reste du document.
    """
    base = document_base(soup, page_url)
    origin = origin_of(page_url)
    current = without_fragment(page_url)

    def ranked(tag: Tag) -> int:
        """Attribue une priorité aux liens internes pour choisir les pages à capturer.

        Args:
            tag: Balise HTML à examiner.

        Returns:
            Valeur entière calculée.
        """
        if tag.find_parent(["nav"]) or tag.find_parent(attrs={"role": "navigation"}):
            return 0
        if tag.find_parent(["header", "footer"]):
            return 1
        return 2

    anchors = [tag for tag in soup.find_all(["a", "area"], href=True)]
    links: list[str] = []
    for tag in sorted(anchors, key=ranked):
        value = str(tag.get("href") or "").strip()
        if not value or value.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        absolute = without_fragment(urljoin(base, value))
        if absolute == current or origin_of(absolute) != origin or not is_page_url(absolute):
            continue
        if absolute not in links:
            links.append(absolute)
    return links


# ----------------------------------------------------------------------
# Réécriture du HTML capturé
# ----------------------------------------------------------------------


def _absolute_srcset(value: str, base: str) -> str:
    """Résout les URL d’une liste srcset par rapport à la page d’origine.

    Args:
        value: Valeur à normaliser, valider ou convertir.
        base: Texte associé à « base ».

    Returns:
        Texte prêt à être utilisé par l’appelant.
    """
    candidates = []
    for candidate in value.split(","):
        parts = candidate.strip().split()
        if not parts:
            continue
        parts[0] = urljoin(base, parts[0])
        candidates.append(" ".join(parts))
    return ", ".join(candidates)


def rewrite_page(
    html: str,
    page_url: str,
    key: str,
    resources: dict[str, str],
    pages: dict[str, str],
) -> str:
    """
    Réécrit le HTML rendu d'une page capturée.

    - ressources téléchargées (``resources`` : adresse → chemin local) et pages
      capturées (``pages``) : liens relatifs vers les copies locales ;
    - autres adresses : rendues absolues, pour pointer vers le site d'origine ;
    - balise <base> retirée (les liens sont déjà résolus) ;
    - règle CSP ajoutée en tête de <head> : les scripts ne se réexécutent pas.
    """
    soup = BeautifulSoup(html, "html.parser")
    base = document_base(soup, page_url)
    current = without_fragment(page_url)

    for tag in soup.find_all("base"):
        tag.decompose()

    for name, attribute in DOWNLOADED_RESOURCES:
        for tag in soup.find_all(name):
            value = str(tag.get(attribute) or "").strip()
            if not value or value.startswith(("data:", "javascript:", "#")):
                continue
            absolute = urljoin(base, value)
            target = resources.get(without_fragment(absolute))
            tag[attribute] = relative_link(key, target) if target else absolute

    for name, attribute in ABSOLUTE_ONLY:
        for tag in soup.find_all(name):
            value = str(tag.get(attribute) or "").strip()
            if value and not value.startswith(("data:", "javascript:", "#")):
                tag[attribute] = urljoin(base, value)

    for name in SRCSET_TAGS:
        for tag in soup.find_all(name, srcset=True):
            tag["srcset"] = _absolute_srcset(str(tag.get("srcset")), base)

    for tag in soup.find_all(["a", "area"], href=True):
        value = str(tag.get("href") or "").strip()
        if not value or value.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        absolute = urljoin(base, value)
        target_url, fragment = urldefrag(absolute)
        anchor = f"#{fragment}" if fragment else ""
        if target_url == current:
            tag["href"] = anchor or relative_link(key, key)
        elif target_url in pages:
            tag["href"] = relative_link(key, pages[target_url]) + anchor
        else:
            tag["href"] = absolute

    head = soup.find("head")
    if not isinstance(head, Tag):
        head = soup.new_tag("head")
        html_tag = soup.find("html")
        if isinstance(html_tag, Tag):
            html_tag.insert(0, head)
        else:
            soup.insert(0, head)
    csp = soup.new_tag("meta", attrs={"http-equiv": "Content-Security-Policy", "content": CSP_CONTENT})
    charset = head.find("meta", charset=True)
    if isinstance(charset, Tag):
        charset.insert_after(csp)  # la déclaration d'encodage reste en tête
    else:
        head.insert(0, csp)

    return str(soup)


def inventory_is_complete(rendered: dict[str, str], captured_urls: set[str]) -> bool:
    """Vrai si chaque page interne liée depuis une page capturée a elle-même été capturée."""
    for url, html in rendered.items():
        soup = BeautifulSoup(html, "html.parser")
        if any(link not in captured_urls for link in internal_page_links(soup, url)):
            return False
    return True


# ----------------------------------------------------------------------
# Capture avec le navigateur
# ----------------------------------------------------------------------

_NETWORK_MESSAGES = (
    ("ERR_NAME_NOT_RESOLVED", "Adresse introuvable : vérifiez le lien saisi."),
    ("ERR_INTERNET_DISCONNECTED", "Pas de connexion Internet."),
    ("ERR_CONNECTION_REFUSED", "Le site refuse la connexion."),
    ("ERR_CONNECTION_TIMED_OUT", "Le site ne répond pas."),
    ("ERR_CONNECTION_RESET", "La connexion avec le site a été interrompue."),
    ("ERR_CERT", "Le certificat de sécurité du site n'est pas valide."),
    ("ERR_SSL", "La connexion sécurisée avec le site a échoué."),
    ("ERR_TOO_MANY_REDIRECTS", "Le site redirige en boucle."),
)


def network_error_message(url: str, error: Exception) -> str:
    """Message lisible pour une erreur de chargement Playwright."""
    text = str(error)
    if "Timeout" in type(error).__name__ or "Timeout" in text.split("\n")[0]:
        return f"La page {url} n'a pas fini de se charger à temps."
    for code, message in _NETWORK_MESSAGES:
        if code in text:
            return f"{message} ({url})"
    first_line = text.strip().splitlines()[0] if text.strip() else type(error).__name__
    return f"La page {url} n'a pas pu être ouverte ({first_line[:160]})."


_SCROLL_SCRIPT = """
async () => {
    const step = Math.max(window.innerHeight, 400);
    const limit = Math.min(document.documentElement.scrollHeight, 30000);
    for (let y = 0; y < limit; y += step) {
        window.scrollTo(0, y);
        await new Promise((resolve) => setTimeout(resolve, 100));
    }
    window.scrollTo(0, 0);
}
"""


class _Budget:
    """Suit les plafonds de nombre de ressources et de volume pendant la capture."""

    def __init__(self, limits: CaptureLimits):
        """Initialise les données et dépendances de _Budget.

        Args:
            limits: Donnée « limits » utilisée par ce traitement.
        """
        self.limits = limits
        self.count = 0
        self.bytes = 0

    def allows(self, size: int) -> bool:
        """Vérifie si une ressource supplémentaire respecte les limites de téléchargement.

        Args:
            size: Taille de la ressource en octets.

        Returns:
            Vrai si la condition décrite est satisfaite, faux sinon.
        """
        return (
            self.count < self.limits.max_resources
            and size <= self.limits.max_resource_bytes
            and self.bytes + size <= self.limits.max_total_bytes
        )

    def take(self, size: int) -> None:
        """Ajoute la ressource téléchargée au décompte et au volume utilisés.

        Args:
            size: Taille de la ressource en octets.
        """
        self.count += 1
        self.bytes += size


async def _open(page, url: str, limits: CaptureLimits) -> tuple[str, str]:
    """Charge une page et retourne (adresse finale, HTML rendu)."""
    try:
        response = await page.goto(url, wait_until="load", timeout=limits.page_timeout_ms)
    except Exception as error:
        raise SiteCaptureError(network_error_message(url, error)) from error

    if response is not None:
        if response.status >= 400:
            raise SiteCaptureError(f"La page {url} a répondu avec l'erreur HTTP {response.status}.")
        content_type = (await response.all_headers()).get("content-type", "")
        if content_type and "html" not in content_type.lower():
            kind = content_type.split(";")[0].strip()
            raise SiteCaptureError(f"Le lien {url} ne mène pas à une page HTML (type : {kind}).")

    try:
        await page.wait_for_load_state("networkidle", timeout=5000)
    except Exception:
        pass  # Requêtes en continu (analytique, flux) : le rendu chargé suffit.
    try:
        await page.evaluate(_SCROLL_SCRIPT)  # déclenche le chargement différé des images
        await page.wait_for_timeout(300)
    except Exception:
        pass
    return without_fragment(page.url), await page.content()


async def _screenshots(page, directory: Path, limits: CaptureLimits) -> list[Path]:
    """Capture du premier écran et de la page entière (hauteur bornée)."""
    directory.mkdir(parents=True, exist_ok=True)
    first_screen = directory / "premier-ecran.png"
    full_page = directory / "page-entiere.png"
    await page.screenshot(path=str(first_screen))
    height = await page.evaluate("() => document.documentElement.scrollHeight")
    clip = None
    if isinstance(height, (int, float)) and height > limits.screenshot_max_height:
        clip = {"x": 0, "y": 0, "width": limits.viewport_width, "height": limits.screenshot_max_height}
    await page.screenshot(path=str(full_page), full_page=True, clip=clip)
    return [first_screen, full_page]


async def _download(request, url: str, origin: str, budget: _Budget, limits: CaptureLimits):
    """Télécharge une ressource : (chemin local, contenu), ou None si refusée ou indisponible."""
    try:
        response = await request.get(url, timeout=limits.resource_timeout_ms, fail_on_status_code=False)
    except Exception:
        return None
    try:
        if not response.ok:
            return None
        headers = response.headers
        declared = int(headers.get("content-length") or 0)
        if not budget.allows(declared):
            return None
        body = await response.body()
    finally:
        await response.dispose()
    if not budget.allows(len(body)):
        return None
    budget.take(len(body))
    return resource_key(url, origin, headers.get("content-type")), body


async def _with_browser(callback):
    """Ouvre un navigateur pour la capture et garantit sa fermeture après le traitement.

    Args:
        callback: Fonction appelée pendant que le navigateur est disponible.

    Returns:
        Résultat produit pour les données fournies.

    Raises:
        SiteCaptureError: Aucun navigateur compatible (Edge ou Chrome) n'est disponible pour ouvrir le lien.
    """
    from playwright.async_api import async_playwright

    from accessi_code.analysis.browser import launch_local_browser

    async with async_playwright() as playwright:
        try:
            browser = await launch_local_browser(playwright)
        except Exception as error:
            raise SiteCaptureError(
                "Aucun navigateur compatible (Edge ou Chrome) n'est disponible pour ouvrir le lien."
            ) from error
        try:
            return await callback(browser)
        finally:
            await browser.close()


async def capture_site(url: str, destination: Path, limits: CaptureLimits | None = None) -> SiteCapture:
    """
    Capture la page ``url`` et quelques pages internes dans ``destination``.

    ``destination/site`` reçoit les pages et ressources (arborescence du site),
    ``destination/captures`` les captures d'écran de la page saisie.

    Raises:
        SiteCaptureError: lien invalide, navigateur absent, page inaccessible.
    """
    limits = limits or CaptureLimits()
    start_url = normalize_url(url)
    site_root = destination / "site"
    site_root.mkdir(parents=True, exist_ok=True)

    async def run(browser) -> SiteCapture:
        """Construit la copie de la page, des ressources et des pages internes dans le navigateur ouvert.

        Args:
            browser: Instance de navigateur ouverte pour le traitement.

        Returns:
            Résultat produit pour les données fournies.
        """
        context = await browser.new_context(
            viewport={"width": limits.viewport_width, "height": limits.viewport_height},
            locale="fr-FR",
        )
        try:
            page = await context.new_page()
            main_url, main_html = await _open(page, start_url, limits)
            screenshots = await _screenshots(page, destination / "captures", limits)

            notices: list[str] = []
            rendered: dict[str, str] = {main_url: main_html}
            # Adresse demandée → adresse finale, après redirection.
            aliases: dict[str, str] = {start_url: main_url}
            candidates = internal_page_links(BeautifulSoup(main_html, "html.parser"), main_url)
            for link in candidates:
                if len(rendered) >= limits.max_pages:
                    break
                # « / » et « /index.html » : même page, déjà capturée.
                same = next((known for known in rendered if page_key(known) == page_key(link)), None)
                if same is not None:
                    aliases[link] = same
                    continue
                try:
                    final_url, html = await _open(page, link, limits)
                except SiteCaptureError as error:
                    notices.append(f"Page interne non capturée : {error}")
                    continue
                if origin_of(final_url) == origin_of(main_url):
                    rendered.setdefault(final_url, html)
                    aliases[link] = final_url

            origin = origin_of(main_url)
            pages: dict[str, str] = {}
            used_keys: set[str] = set()
            for page_url in rendered:
                key = page_key(page_url)
                if key in used_keys:
                    key = _with_query_hash(key, page_url)
                used_keys.add(key)
                pages[page_url] = key
            # Liens vers une adresse redirigée : même copie locale.
            links_to_pages = {**{alias: pages[final] for alias, final in aliases.items()}, **pages}

            budget = _Budget(limits)
            resources: dict[str, str] = {}
            files: list[Path] = []
            skipped = 0
            for page_url, html in rendered.items():
                for resource_url in resource_urls(BeautifulSoup(html, "html.parser"), page_url):
                    if resource_url in resources:
                        continue
                    downloaded = await _download(context.request, resource_url, origin, budget, limits)
                    if downloaded is None:
                        skipped += 1
                        continue
                    key, body = downloaded
                    if key in used_keys:
                        key = _with_query_hash(key, resource_url)
                    used_keys.add(key)
                    path = site_root / key
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(body)
                    resources[resource_url] = key
                    files.append(path)

            page_files: dict[str, Path] = {}
            for page_url, html in rendered.items():
                key = pages[page_url]
                path = site_root / key
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(rewrite_page(html, page_url, key, resources, links_to_pages), encoding="utf-8")
                page_files[page_url] = path

            if skipped:
                notices.append(
                    f"{skipped} ressource(s) de la page n'ont pas pu être téléchargées (indisponibles ou trop "
                    "volumineuses) : les tests qui en dépendent peuvent rester à vérifier."
                )

            return SiteCapture(
                url=main_url,
                root=site_root,
                main_page=page_files[main_url],
                pages=[CapturedPage(url=page_url, key=key) for page_url, key in pages.items()],
                files=[*page_files.values(), *files],
                screenshots=screenshots,
                inventory_complete=inventory_is_complete(rendered, set(links_to_pages)),
                notices=notices,
            )
        finally:
            await context.close()

    return await _with_browser(run)


async def capture_screenshots(url: str, destination: Path, limits: CaptureLimits | None = None) -> list[Path]:
    """
    Captures d'écran seules de la page ``url`` (premier écran et page entière).

    Raises:
        SiteCaptureError: lien invalide, navigateur absent, page inaccessible.
    """
    limits = limits or CaptureLimits()
    start_url = normalize_url(url)

    async def run(browser) -> list[Path]:
        """Ouvre la page et crée les captures dans le navigateur ouvert.

        Args:
            browser: Instance de navigateur ouverte pour le traitement.

        Returns:
            Liste des chemin locals qui correspondent aux données soumises.
        """
        context = await browser.new_context(
            viewport={"width": limits.viewport_width, "height": limits.viewport_height},
            locale="fr-FR",
        )
        try:
            page = await context.new_page()
            await _open(page, start_url, limits)
            return await _screenshots(page, destination, limits)
        finally:
            await context.close()

    return await _with_browser(run)


class UrlCapturer:
    """Point d'injection de la capture dans l'orchestrateur (remplacé par un double dans les tests)."""

    def __init__(self, limits: CaptureLimits | None = None):
        """Initialise les données et dépendances de UrlCapturer.

        Args:
            limits: Donnée « limits » utilisée par ce traitement.
        """
        self.limits = limits or CaptureLimits()

    async def site(self, url: str, destination: Path) -> SiteCapture:
        """Capture le contenu et les ressources utiles d’un site à l’adresse fournie.

        Args:
            url: Adresse de la page ou de la ressource.
            destination: Dossier ou chemin de destination des fichiers produits.

        Returns:
            Résultat produit pour les données fournies.
        """
        return await capture_site(url, destination, self.limits)

    async def screenshots(self, url: str, destination: Path) -> list[Path]:
        """Prend les captures d’écran de la page sans constituer une copie de ses fichiers.

        Args:
            url: Adresse de la page ou de la ressource.
            destination: Dossier ou chemin de destination des fichiers produits.

        Returns:
            Liste des chemin locals qui correspondent aux données soumises.
        """
        return await capture_screenshots(url, destination, self.limits)
