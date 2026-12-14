"""Emplacement d'un élément (ligne et extrait HTML) et son report dans les Finding."""

from bs4 import BeautifulSoup, Tag

from accessi_code.analysis.location import (
    SNIPPET_LIMIT,
    element_snippet,
    locate,
    locate_in_source,
    opening_tag,
    source_file_name,
)
from accessi_code.models.audit_context import AuditContext
from accessi_code.models.audit_file import AuditFile
from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.outcomes import make_outcome

HTML = '<html>\n<body>\n<p>Texte</p>\n<iframe src="carte.html"\n  title="Carte"></iframe>\n</body>\n</html>'


def _iframe() -> Tag:
    """Provide the iframe fixture or helper used by this scenario.

    Returns:
        The result or test double prepared for the scenario.
    """
    return BeautifulSoup(HTML, "html.parser").iframe


def test_locate_returns_line_and_snippet():
    """Verify that locate returns line and snippet."""
    assert locate(_iframe()) == (4, '<iframe src="carte.html" title="Carte"></iframe>')


def test_locate_without_element():
    """Verify the locate without element scenario."""
    assert locate(None) == (None, None)


def test_element_built_in_code_has_no_line():
    """Verify that element built in code has no line."""
    tag = BeautifulSoup("", "html.parser").new_tag("img", src="x.png")
    assert locate(tag) == (None, '<img src="x.png">')


def test_long_element_keeps_only_its_opening_tag():
    """Verify that long element keeps only its opening tag."""
    soup = BeautifulSoup(f'<div id="bloc" class="a > b">{"mot " * 100}</div>', "html.parser")
    assert element_snippet(soup.div) == '<div id="bloc" class="a &gt; b">'


def test_very_long_opening_tag_is_truncated():
    """Verify that very long opening tag is truncated."""
    soup = BeautifulSoup(f'<iframe title="{"x" * 300}"></iframe>', "html.parser")
    snippet = element_snippet(soup.iframe)
    assert len(snippet) == SNIPPET_LIMIT
    assert snippet.endswith("…")


def test_make_outcome_fills_location_from_node():
    """Verify the make outcome fills location from node scenario."""
    outcome = make_outcome(Status.FAIL, "iframe[index=0]", "Problème.", "Corriger.", node=_iframe(), src="x")
    assert outcome.finding is not None
    assert (outcome.finding.line, outcome.finding.snippet) == (4, '<iframe src="carte.html" title="Carte"></iframe>')
    assert outcome.finding.evidence == {"src": "x"}


def test_make_outcome_without_node_or_finding():
    """Verify the make outcome without node or finding scenario."""
    outcome = make_outcome(Status.FAIL, "iframe[index=0]", "Problème.")
    assert outcome.finding is not None
    assert (outcome.finding.line, outcome.finding.snippet) == (None, None)
    assert make_outcome(Status.PASS, node=_iframe()).finding is None


def test_opening_tag_keeps_real_attributes_and_applies_changes():
    """Verify that opening tag keeps real attributes and applies changes."""
    soup = BeautifulSoup('<iframe id="c" src="m.html" title="">texte</iframe>', "html.parser")
    assert opening_tag(soup.iframe) == '<iframe id="c" src="m.html" title="">'
    assert opening_tag(soup.iframe, title="Carte") == '<iframe id="c" src="m.html" title="Carte">'
    assert opening_tag(soup.iframe, title=None, lang="fr") == '<iframe id="c" src="m.html" lang="fr">'


def _context(tmp_path, *files: tuple[str, str]) -> AuditContext:
    """Provide the context fixture or helper used by this scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        *files: Scenario value for files.

    Returns:
        The result or test double prepared for the scenario.
    """
    source = tmp_path / "source"
    audit_files = [AuditFile(original, source / copy, ".html") for original, copy in files]
    return AuditContext(audit_id="x", workspace_path=tmp_path, files=audit_files)


def test_source_file_name_keeps_the_site_tree(tmp_path):
    """Verify that source file name keeps the site tree.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    context = _context(tmp_path, ("contact.html", "pages/contact.html"))
    assert source_file_name(context, tmp_path / "source" / "pages" / "contact.html") == "pages/contact.html"


def test_source_file_name_uses_original_name_of_a_renamed_copy(tmp_path):
    """Verify that source file name uses original name of a renamed copy.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    context = _context(tmp_path, ("index.html", "index_2.html"))
    assert source_file_name(context, tmp_path / "source" / "index_2.html") == "index.html"


def test_source_file_name_outside_the_workspace(tmp_path):
    """Verify the source file name outside the workspace scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    context = _context(tmp_path)
    assert source_file_name(context, tmp_path / "ailleurs" / "page.html") == "page.html"
    assert source_file_name(context, None) is None


def test_locate_in_source_gives_line_and_code_of_a_file():
    """Verify the locate in source gives line and code of a file scenario."""
    code = "// minuteur\n\n  setTimeout(go, 500);\nfin();"
    assert locate_in_source(code, code.index("setTimeout")) == (3, "setTimeout(go, 500);")
    assert locate_in_source(code, 0) == (1, "// minuteur")
    assert locate_in_source(code, len(code) + 1) == (None, None)


def test_locate_in_source_truncates_long_lines():
    """Verify the locate in source truncates long lines scenario."""
    line, snippet = locate_in_source("x" * 300, 10)
    assert line == 1
    assert len(snippet) == SNIPPET_LIMIT


def test_make_outcome_with_location_in_another_file():
    """Verify the make outcome with location in another file scenario."""
    outcome = make_outcome(
        Status.FAIL, "app.js", "Problème.", "Corriger.", file="js/app.js", line=12, snippet="go();", code="x"
    )
    assert outcome.finding is not None
    assert (outcome.finding.file, outcome.finding.line, outcome.finding.snippet) == ("js/app.js", 12, "go();")
    assert outcome.finding.evidence == {"code": "x"}


def test_make_outcome_explicit_location_wins_over_node():
    """Verify the make outcome explicit location wins over node scenario."""
    outcome = make_outcome(Status.FAIL, "iframe[index=0]", "Problème.", node=_iframe(), line=9)
    assert outcome.finding is not None
    assert (outcome.finding.file, outcome.finding.line) == (None, 9)
    assert outcome.finding.snippet == '<iframe src="carte.html" title="Carte"></iframe>'
