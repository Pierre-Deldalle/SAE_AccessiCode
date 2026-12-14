"""12.4 — fonctionnalité d'accès au plan du site, identique entre pages."""

from accessi_code.analysis.navigation import (
    finding,
    kind,
    page_file,
    pages,
    proof_check,
    relative_order,
    result,
    sitemap_access,
)
from accessi_code.models.capabilities import Capability
from accessi_code.rgaa.base import RGAATest


class _SitemapAccess(RGAATest):
    """Fournit les vérifications communes d’accès au plan du site."""

    required_capabilities = frozenset({Capability.DOM})
    # Preuves collectées dans le navigateur (ContextEnricher).
    optional_capabilities = frozenset({Capability.BROWSER_INTERACTION})

    async def run(self, context, services=None):
        """Exécute le contrôle sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Résultat produit pour les données fournies.
        """
        all_pages = pages(context)
        if len(all_pages) < 2:
            return result(self, 0, empty="Comparaison entre pages non applicable : page unique.")
        snapshots = [(soup, sitemap_access(soup)) for soup in all_pages.values()]
        # Élément d'accès de la page auditée, pour situer les observations qui la concernent.
        own = next((tag for soup, tag in snapshots if soup is context.dom and tag is not None), None)
        node = own or context.dom.html
        if all(tag is None for _, tag in snapshots):
            if context.site_inventory_complete:
                return result(self, 0, empty="Aucun accès au plan du site dans l'ensemble inventorié.")
            return result(
                self,
                len(snapshots),
                reviews=[
                    finding(
                        node,
                        context.dom,
                        "Accès au plan du site non identifié.",
                        "Fournir les pages du même ensemble.",
                    )
                ],
            )
        failures, reviews = [], []
        lacking = [(key, soup) for key, soup in all_pages.items() if sitemap_access(soup) is None]
        if lacking:
            # Situé sur la première page où l'accès manque (page auditée ou autre page).
            key, soup = lacking[0]
            failures.append(
                finding(
                    soup.html or soup,
                    soup,
                    "Accès au plan du site absent sur certaines pages.",
                    "Rendre l'accès disponible dans l'ensemble de pages.",
                    file=page_file(context, soup),
                    pages=[key for key, _ in lacking],
                )
            )
        elif self.test_id == "12.4.1":
            if len({kind(tag) for _, tag in snapshots}) != 1:
                failures.append(
                    finding(
                        node,
                        context.dom,
                        "La nature de la fonctionnalité d'accès varie.",
                        "Employer le même mécanisme d'accès au plan du site.",
                    )
                )
        elif self.test_id == "12.4.2":
            f, r = proof_check(
                context,
                self,
                "same_visual_position",
                node,
                context.dom,
                "Position visuelle de l'accès au plan",
            )
            failures.extend(f)
            reviews.extend(r)
        else:
            signatures = [relative_order(soup, tag) for soup, tag in snapshots]
            if len(set(signatures)) != 1:
                failures.append(
                    finding(
                        node,
                        context.dom,
                        "L'ordre relatif de l'accès au plan varie dans le DOM.",
                        "Conserver le même ordre relatif dans la structure.",
                    )
                )
        return result(self, len(snapshots), failures, reviews)


class Test1241(_SitemapAccess):
    """Contrôle 12.4.1, rattaché à ce critère du RGAA. Dans chaque ensemble de pages, la page « plan du site » est-
    elle accessible à partir d’une fonctionnalité identique ?
    """

    test_id = "12.4.1"
    criterion_id = "12.4"


class Test1242(_SitemapAccess):
    """Contrôle 12.4.2, rattaché à ce critère du RGAA. Dans chaque ensemble de pages, la page « plan du site » est-
    elle accessible à partir d’une fonctionnalité identique ?
    """

    test_id = "12.4.2"
    criterion_id = "12.4"


class Test1243(_SitemapAccess):
    """Contrôle 12.4.3, rattaché à ce critère du RGAA. Dans chaque ensemble de pages, la page « plan du site » est-
    elle accessible à partir d’une fonctionnalité identique ?
    """

    test_id = "12.4.3"
    criterion_id = "12.4"
