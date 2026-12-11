"""Construction du contexte d'audit à partir des fichiers importés."""

from pathlib import Path

from accessi_code.analysis.navigation import is_site_inventory_complete
from accessi_code.input.extractors.css import extract_css
from accessi_code.input.extractors.html import extract_html
from accessi_code.input.file_classifier import (
    is_css_file,
    is_html_file,
    is_image_file,
    pick_main_html,
)
from accessi_code.input.file_collector import FileCollector
from accessi_code.models.audit_context import AuditContext


class AuditContextBuilder:
    """
    Construit un AuditContext à partir de fichiers fournis
    par l'utilisateur.
    """

    def __init__(
        self,
        workspace_root: Path,
    ):
        """Crée un builder qui stockera les audits sous ``workspace_root``."""

        self.collector = FileCollector(workspace_root=workspace_root)

    def build(
        self,
        input_files: list[Path],
        site_root: Path | None = None,
        main_html: Path | None = None,
    ) -> AuditContext:
        """
        Construit un contexte d'audit à partir des fichiers reçus.

        Deux modes sont disponibles :
        - sans site_root : import individuel avec copie à plat ;
        - avec site_root : conservation de l'arborescence du site.

        Args:
            input_files: Fichiers source à copier et analyser.
            site_root: Répertoire racine du site, facultatif.
            main_html: Fichier source de la page principale, facultatif
                (par défaut : index.html, sinon le premier document HTML).

        Returns:
            Le contexte contenant les fichiers copiés, les images détectées,
            les feuilles CSS et la page HTML principale extraite,
            le cas échéant.
        """

        (
            audit_id,
            workspace_path,
            files,
        ) = self.collector.collect(
            input_files,
            site_root=site_root,
        )

        context = AuditContext(
            audit_id=audit_id,
            workspace_path=workspace_path,
            files=files,
        )

        # Copie, dans l'audit, du fichier désigné comme page principale.
        main_copy = None
        if main_html is not None:
            wanted = Path(main_html).resolve()
            main_copy = next(
                (
                    copied.path
                    for source, copied in zip(input_files, files, strict=True)
                    if Path(source).resolve() == wanted
                ),
                None,
            )

        self._extract_files(context, main_copy)

        return context

    def _extract_files(
        self,
        context: AuditContext,
        main_html: Path | None = None,
    ) -> None:
        """
        Extrait les informations utiles de chaque fichier du contexte.

        La page principale est ``main_html`` si elle est donnée, sinon
        index.html (ou index.htm) si elle est fournie, sinon le premier
        document HTML. Le DOM de chaque page est aussi
        conservé dans ``page_doms``.
        Tous les fichiers image sont conservés dans ``image_files``.
        Toutes les feuilles CSS fournies sont extraites.
        """

        html_files = [file for file in context.files if is_html_file(file.path)]

        image_files = [file for file in context.files if is_image_file(file.path)]

        css_files = [file for file in context.files if is_css_file(file.path)]

        context.image_files = [file.path for file in image_files]

        if html_files:
            html_paths = [file.path for file in html_files]
            main_path = main_html if main_html in html_paths else html_paths[pick_main_html(html_paths)]
            self._extract_main_html(
                context,
                main_path,
            )
            self._extract_page_doms(context, [file.path for file in html_files])
            # Ensemble de pages complet : toutes les pages internes liées ont été importées.
            context.site_inventory_complete = is_site_inventory_complete(context.page_doms)

        for css_file in css_files:
            self._extract_css_file(
                context,
                css_file.path,
            )

    @staticmethod
    def _extract_main_html(
        context: AuditContext,
        html_path: Path,
    ) -> None:
        """
        Extrait le document HTML principal.

        La page principale est choisie par ``pick_main_html`` : la page
        d'accueil (index.html) si elle est fournie, sinon le premier
        document HTML.

        Args:
            context: Contexte à enrichir en place.
            html_path: Chemin du document HTML à analyser.
        """

        extraction = extract_html(html_path)

        context.html_path = html_path
        context.html_source = extraction.source
        context.dom = extraction.dom
        context.doctype = extraction.doctype

    @staticmethod
    def _extract_page_doms(
        context: AuditContext,
        html_paths: list[Path],
    ) -> None:
        """
        Conserve le DOM de chaque page HTML importée (utilisé par le test 11.3.2).

        Les pages sont indexées par leur chemin relatif dans l'audit
        (par exemple « index.html » ou « contact/index.html »). La page
        principale réutilise le DOM déjà extrait.
        """

        source_root = context.workspace_path / "source"

        for html_path in html_paths:
            try:
                key = html_path.relative_to(source_root).as_posix()
            except ValueError:
                key = html_path.name

            if html_path == context.html_path:
                context.page_doms[key] = context.dom
            else:
                context.page_doms[key] = extract_html(html_path).dom

    @staticmethod
    def _extract_css_file(
        context: AuditContext,
        css_path: Path,
    ) -> None:
        """
        Extrait le contenu d'une feuille CSS.

        Le chemin et le contenu source sont conservés dans l'AuditContext.

        Args:
            context: Contexte à enrichir en place.
            css_path: Chemin de la feuille CSS à analyser.
        """

        extraction = extract_css(css_path)

        context.css_files.append(css_path)
        context.css_sources[css_path] = extraction.source
