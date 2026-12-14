"""
Découpage de la capture d'écran pleine page pour l'IA de vision.

Une capture pleine page peut mesurer 1280 × 8000 pixels : le modèle de vision
la réduirait au point de rendre le texte illisible. Elle est donc découpée en
parties de la hauteur d'un écran, qui se chevauchent un peu pour qu'aucune
ligne de texte ne soit coupée sans apparaître entière dans une autre partie.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from accessi_code.models.audit_context import AuditContext

SECTION_HEIGHT = 1000
SECTION_OVERLAP = 80
MAX_SECTIONS = 6
# Bas de page plus court : rattaché à la partie précédente plutôt qu'observé seul.
MIN_LAST_SECTION = 300
SECTIONS_DIRECTORY = "parties"


def _height(path: Path) -> int:
    """Lit la hauteur en pixels de l’image de capture et renvoie −1 quand elle est illisible.

    Args:
        path: Chemin du fichier ou dossier concerné.

    Returns:
        Hauteur en pixels, ou −1 si l’image ne peut pas être lue.
    """
    try:
        with Image.open(path) as image:
            return image.height
    except OSError:
        return -1


def full_page_screenshot(context: AuditContext) -> Path | None:
    """Capture la plus haute du contexte (la page entière, si elle a été prise), ou None."""
    candidates = [path for path in context.screenshots if Path(path).is_file()]
    if not candidates:
        return None
    best = max(candidates, key=_height)
    return best if _height(best) > 0 else None


def split_screenshot(
    path: Path,
    destination: Path,
    *,
    section_height: int = SECTION_HEIGHT,
    overlap: int = SECTION_OVERLAP,
    max_sections: int = MAX_SECTIONS,
    min_last_section: int = MIN_LAST_SECTION,
) -> list[Path]:
    """
    Parties de la capture, de haut en bas, enregistrées dans ``destination``.

    Les parties déjà découpées sont réutilisées (les tests 3.1 et 10.9 partagent
    la même capture). Au-delà de ``max_sections``, le bas de la page est ignoré.
    Une dernière partie de moins de ``min_last_section`` pixels (souvent le seul
    pied de page) est rattachée à la précédente : un appel au VLM de moins.
    """
    step = max(1, section_height - overlap)
    with Image.open(path) as image:
        width, height = image.size
        all_tops = list(range(0, max(height - overlap, 1), step))
        tops = all_tops[:max_sections]
        bottoms = [min(top + section_height, height) for top in tops]
        if len(tops) == len(all_tops) and len(tops) > 1 and height - tops[-1] < min_last_section:
            tops.pop()
            bottoms.pop()
            bottoms[-1] = height
        destination.mkdir(parents=True, exist_ok=True)
        sections = []
        for number, (top, bottom) in enumerate(zip(tops, bottoms, strict=True), start=1):
            section = destination / f"{path.stem}-{number:02d}.png"
            if not section.is_file():
                image.crop((0, top, width, bottom)).save(section)
            sections.append(section)
    return sections


def page_sections(context: AuditContext) -> list[Path]:
    """Parties de la capture pleine page du contexte ; liste vide sans capture."""
    screenshot = full_page_screenshot(context)
    if screenshot is None:
        return []
    return split_screenshot(screenshot, screenshot.parent / SECTIONS_DIRECTORY)
