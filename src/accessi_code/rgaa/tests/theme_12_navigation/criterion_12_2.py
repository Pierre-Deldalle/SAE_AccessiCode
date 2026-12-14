"""12.2.1 — constance du menu : ordre DOM et position visuelle."""

from accessi_code.analysis.navigation import evidence, finding, navs, pages, proof_check, relative_order, result
from accessi_code.models.capabilities import Capability
from accessi_code.rgaa.base import RGAATest


class Test1221(RGAATest):
    """Contrôle 12.2.1, rattaché à ce critère du RGAA. Dans chaque ensemble de pages, le menu et les barres de
    navigation sont-ils toujours à la même place (hors cas particuliers) ?
    """

    test_id = "12.2.1"
    criterion_id = "12.2"
    required_capabilities = frozenset({Capability.DOM})
    # Preuves collectées dans le navigateur (ContextEnricher).
    optional_capabilities = frozenset({Capability.BROWSER_INTERACTION})

    async def run(self, context, services=None):
        """Exécute le contrôle 12.2.1 sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Résultat produit pour les données fournies.
        """
        all_pages = pages(context)
        if len(all_pages) < 2 or evidence(context, self.test_id).get("home_or_process_or_user_change") is True:
            return result(self, 0, empty="Page unique, accueil ou exception documentée.")
        snapshots = [(soup, navs(soup)) for soup in all_pages.values()]
        if not any(items for _, items in snapshots):
            return result(self, 0, empty="Aucun menu de navigation.")
        # Premier menu de la page auditée, pour situer les observations.
        own = navs(context.dom)
        node = own[0] if own else context.dom.html
        failures, reviews = [], []
        if any(len(items) != len(snapshots[0][1]) for _, items in snapshots):
            reviews.append(
                finding(
                    node,
                    context.dom,
                    "Le nombre de menus varie entre les pages.",
                    "Vérifier la constance des menus et les exceptions de processus.",
                )
            )
        elif all(items for _, items in snapshots):
            signatures = [tuple(relative_order(soup, tag) for tag in items) for soup, items in snapshots]
            if any(signature != signatures[0] for signature in signatures[1:]):
                failures.append(
                    finding(
                        node,
                        context.dom,
                        "L'ordre relatif des menus varie dans le DOM.",
                        "Conserver l'ordre relatif des barres de navigation.",
                    )
                )
        f, r = proof_check(context, self, "same_visual_position", node, context.dom, "Position visuelle des menus")
        return result(self, len(all_pages), failures + f, reviews + r)
