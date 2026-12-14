"""Découpage de la capture d'écran pleine page pour l'IA de vision."""

from pathlib import Path

from PIL import Image

from accessi_code.analysis.screenshots import full_page_screenshot, page_sections, split_screenshot
from accessi_code.models.audit_context import AuditContext


def _png(path: Path, width: int, height: int) -> Path:
    """Provide the png fixture or helper used by this scenario.

    Args:
        path: Scenario value for path.
        width: Scenario value for width.
        height: Scenario value for height.

    Returns:
        The result or test double prepared for the scenario.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (width, height), "white").save(path)
    return path


def test_split_covers_the_page_with_overlap(tmp_path):
    """Verify the split covers the page with overlap scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    shot = _png(tmp_path / "page-entiere.png", 200, 2600)

    sections = split_screenshot(shot, tmp_path / "parties", section_height=1000, overlap=80)

    assert [path.name for path in sections] == ["page-entiere-01.png", "page-entiere-02.png", "page-entiere-03.png"]
    with Image.open(sections[0]) as first, Image.open(sections[-1]) as last:
        assert first.size == (200, 1000)
        assert last.size == (200, 2600 - 1840)


def test_short_last_section_is_merged_into_previous(tmp_path):
    """Verify that short last section is merged into previous.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    shot = _png(tmp_path / "page.png", 200, 1990)

    sections = split_screenshot(shot, tmp_path / "parties", section_height=1000, overlap=80)

    assert len(sections) == 2
    with Image.open(sections[-1]) as last:
        assert last.size == (200, 1990 - 920)


def test_short_page_gives_one_section(tmp_path):
    """Verify the short page gives one section scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    shot = _png(tmp_path / "page.png", 200, 700)
    assert len(split_screenshot(shot, tmp_path / "parties")) == 1


def test_split_is_limited_and_reuses_existing_sections(tmp_path):
    """Verify that split is limited and reuses existing sections.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    shot = _png(tmp_path / "page.png", 100, 20000)
    sections = split_screenshot(shot, tmp_path / "parties", max_sections=3)
    assert len(sections) == 3

    stamp = sections[0].stat().st_mtime_ns
    split_screenshot(shot, tmp_path / "parties", max_sections=3)
    assert sections[0].stat().st_mtime_ns == stamp


def test_page_sections_use_the_tallest_screenshot(tmp_path):
    """Verify the page sections use the tallest screenshot scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    captures = tmp_path / "captures"
    first_screen = _png(captures / "premier-ecran.png", 100, 800)
    full_page = _png(captures / "page-entiere.png", 100, 1900)
    context = AuditContext(audit_id="a", workspace_path=tmp_path, screenshots=[first_screen, full_page])

    assert full_page_screenshot(context) == full_page
    sections = page_sections(context)
    assert [path.parent for path in sections] == [captures / "parties"] * 2


def test_no_screenshot_gives_no_section(tmp_path):
    """Verify the no screenshot gives no section scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    broken = tmp_path / "vide.png"
    broken.write_bytes(b"")
    context = AuditContext(audit_id="a", workspace_path=tmp_path, screenshots=[broken, tmp_path / "absente.png"])
    assert page_sections(context) == []
