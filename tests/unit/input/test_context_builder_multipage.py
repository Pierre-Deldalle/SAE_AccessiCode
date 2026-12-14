from pathlib import Path

from accessi_code.input.context_builder import AuditContextBuilder
from accessi_code.models.result import TestStatus as Status
from accessi_code.rgaa.tests.theme_11_forms.criterion_11_3 import Test1132
from tests.ai_fakes import relevance, text_services


def test_builder_populates_page_doms_and_1132(tmp_path: Path, run_rgaa):
    """Verify the builder populates page doms and 1132 scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
        run_rgaa: Fixture that runs the RGAA check with the supplied context and services.
    """
    first = tmp_path / "index.html"
    second = tmp_path / "contact.html"
    first.write_text('<label for="x">Courriel</label><input id="x" name="email">', encoding="utf-8")
    second.write_text('<label for="y">E-mail</label><input id="y" name="email">', encoding="utf-8")
    context = AuditContextBuilder(tmp_path / "workspace").build([first, second])
    assert set(context.page_doms) == {"index.html", "contact.html"}
    assert context.dom is context.page_doms["index.html"]
    # Libellés différents (« Courriel » / « E-mail ») : cohérence jugée par l'IA.
    result = run_rgaa(Test1132(), context, text_services(relevance_answer=relevance(True)))
    assert result.status == Status.PASS
    assert result.metadata["pages_analyzed"] == 2


def test_builder_main_html_overrides_index(tmp_path: Path):
    """Verify the builder main HTML overrides index scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    site = tmp_path / "site"
    (site / "contact").mkdir(parents=True)
    home = site / "index.html"
    contact = site / "contact" / "index.html"
    home.write_text("<title>Accueil</title>", encoding="utf-8")
    contact.write_text("<title>Contact</title>", encoding="utf-8")

    context = AuditContextBuilder(tmp_path / "workspace").build([home, contact], site, main_html=contact)

    assert context.html_path.relative_to(context.workspace_path / "source").as_posix() == "contact/index.html"
    assert context.dom.title.string == "Contact"
    assert set(context.page_doms) == {"index.html", "contact/index.html"}
    assert context.page_doms["contact/index.html"] is context.dom


def test_builder_unknown_main_html_falls_back_to_index(tmp_path: Path):
    """Verify the builder unknown main HTML falls back to index scenario.

    Args:
        tmp_path: Per-test temporary directory for input and output files.
    """
    home = tmp_path / "index.html"
    home.write_text("<title>Accueil</title>", encoding="utf-8")

    context = AuditContextBuilder(tmp_path / "workspace").build([home], main_html=tmp_path / "absente.html")

    assert context.html_path.name == "index.html"
