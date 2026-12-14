"""12.5 — constance de la fonctionnalité de recherche."""

from accessi_code.analysis.navigation import (
    finding,
    kind,
    page_file,
    pages,
    proof_check,
    relative_order,
    result,
    search_access,
)
from accessi_code.models.capabilities import Capability
from accessi_code.rgaa.base import RGAATest


class _SearchAccess(RGAATest):
    """Fournit les vérifications communes d’accès au moteur de recherche."""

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
        snapshots = [(soup, search_access(soup)) for soup in all_pages.values()]
        # Élément d'accès de la page auditée, pour situer les observations qui la concernent.
        own = next((tag for soup, tag in snapshots if soup is context.dom and tag is not None), None)
        node = own or context.dom.html
        if all(tag is None for _, tag in snapshots):
            if context.site_inventory_complete:
                return result(self, 0, empty="Aucun moteur de recherche dans l'ensemble inventorié.")
            return result(
                self,
                len(snapshots),
                reviews=[
                    finding(
                        node,
                        context.dom,
                        "Moteur de recherche non identifié.",
                        "Importer l'ensemble des pages.",
                    )
                ],
            )
        failures, reviews = [], []
        lacking = [(key, soup) for key, soup in all_pages.items() if search_access(soup) is None]
        if lacking:
            # Situé sur la première page où l'accès manque (page auditée ou autre page).
            key, soup = lacking[0]
            failures.append(
                finding(
                    soup.html or soup,
                    soup,
                    "Moteur de recherche absent sur certaines pages.",
                    "Conserver le même accès à la recherche.",
                    file=page_file(context, soup),
                    pages=[key for key, _ in lacking],
                )
            )
        elif self.test_id == "12.5.1":
            if len({kind(tag) for _, tag in snapshots}) != 1:
                failures.append(
                    finding(
                        node,
                        context.dom,
                        "Le type de contrôle d'accès à la recherche varie.",
                        "Utiliser la même fonctionnalité de recherche.",
                    )
                )
        elif self.test_id == "12.5.2":
            f, r = proof_check(
                context,
                self,
                "same_visual_position",
                node,
                context.dom,
                "Position visuelle de la recherche",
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
                        "L'ordre relatif de la recherche varie dans le DOM.",
                        "Conserver l'ordre relatif de la recherche.",
                    )
                )
        return result(self, len(snapshots), failures, reviews)


class Test1251(_SearchAccess):
    """Contrôle 12.5.1, rattaché à ce critère du RGAA. Dans chaque ensemble de pages, le moteur de recherche est-il
    atteignable de manière identique ?
    """

    test_id = "12.5.1"
    criterion_id = "12.5"


class Test1252(_SearchAccess):
    """Contrôle 12.5.2, rattaché à ce critère du RGAA. Dans chaque ensemble de pages, le moteur de recherche est-il
    atteignable de manière identique ?
    """

    test_id = "12.5.2"
    criterion_id = "12.5"


class Test1253(_SearchAccess):
    """Contrôle 12.5.3, rattaché à ce critère du RGAA. Dans chaque ensemble de pages, le moteur de recherche est-il
    atteignable de manière identique ?
    """

    test_id = "12.5.3"
    criterion_id = "12.5"
