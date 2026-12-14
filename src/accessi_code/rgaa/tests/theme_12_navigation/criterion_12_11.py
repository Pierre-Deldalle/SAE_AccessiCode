"""12.11.1 — accès clavier aux éléments interactifs des contenus additionnels."""

from accessi_code.analysis.navigation import evidence, finding, result
from accessi_code.models.capabilities import Capability
from accessi_code.rgaa.base import RGAATest


class Test12111(RGAATest):
    """Contrôle 12.11.1, rattaché à ce critère du RGAA. Dans chaque page web, les contenus additionnels
    apparaissant au survol, à la prise de focus ou à l’activation d’un composant d’interface sont-ils si
    nécessaire atteignables au clavier ?
    """

    test_id = "12.11.1"
    criterion_id = "12.11"
    required_capabilities = frozenset({Capability.DOM})
    # Preuves collectées dans le navigateur (ContextEnricher).
    optional_capabilities = frozenset({Capability.BROWSER_INTERACTION})

    async def run(self, context, services=None):
        """Exécute le contrôle 12.11.1 sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Résultat produit pour les données fournies.
        """
        soup = context.dom
        proof = evidence(context, self.test_id)
        panels = proof.get("interactive_additional_contents")
        if panels is None:
            # Situé sur le premier déclencheur de contenu additionnel, sinon sur le premier script ou style.
            sources = (
                soup.select("[aria-haspopup], [popover], [onmouseover]")
                or soup.find_all("script")
                or soup.find_all("style")
            )
            if sources:
                return result(
                    self,
                    1,
                    reviews=[
                        finding(
                            sources[0],
                            soup,
                            "Les contenus révélés au survol/focus ne sont pas inventoriés.",
                            "Tester les composants interactifs révélés et documenter leur accès clavier.",
                        )
                    ],
                )
            return result(self, 0, empty="Aucun contenu additionnel interactif détecté dans le HTML statique.")
        if not isinstance(panels, list):
            return result(
                self,
                1,
                reviews=[
                    finding(
                        soup.html or soup, soup, "Preuve non exploitable.", "Fournir une liste de panneaux vérifiés."
                    )
                ],
            )
        failures, reviews = [], []
        for panel in panels:
            value = panel.get("keyboard_reachable") if isinstance(panel, dict) else None
            if value is True:
                continue
            note = finding(
                soup.html or soup,
                soup,
                "Contenu additionnel : accès clavier " + ("impossible." if value is False else "non vérifié."),
                "Rendre les contrôles internes accessibles avec le clavier.",
            )
            (failures if value is False else reviews).append(note)
        return result(self, len(panels), failures, reviews)
