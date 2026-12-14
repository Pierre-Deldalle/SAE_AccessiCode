"""12.6.1 — zones repérables / évitables, notamment par landmarks."""

from accessi_code.analysis.fix_examples import attribute_fix_example, with_example
from accessi_code.analysis.navigation import finding, result, search_zone_example, searches
from accessi_code.models.capabilities import Capability
from accessi_code.rgaa.base import RGAATest

LANDMARKS = {"header": "banner", "nav": "navigation", "main": "main", "footer": "contentinfo"}


class Test1261(RGAATest):
    """Contrôle 12.6.1, rattaché à ce critère du RGAA. Les zones de regroupement de contenus présentes dans
    plusieurs pages web (zones d’en-tête, de navigation principale, de contenu principal, de pied de page et de
    moteur de recherche) peuvent-elles être atteintes ou évitées ?
    """

    test_id = "12.6.1"
    criterion_id = "12.6"
    required_capabilities = frozenset({Capability.DOM})

    async def run(self, context, services=None):
        """Exécute le contrôle 12.6.1 sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Résultat produit pour les données fournies.
        """
        soup = context.dom
        zones = [
            tag
            for tag in soup.find_all(True)
            if tag.name in LANDMARKS or tag.get("role") in {"banner", "navigation", "main", "contentinfo", "search"}
        ]
        zones += [tag for tag in searches(soup) if tag not in zones]
        failures, reviews = [], []
        for tag in zones:
            expected = LANDMARKS.get(tag.name)
            role = tag.get("role")
            if expected and role not in (None, expected):
                reviews.append(
                    finding(
                        tag,
                        soup,
                        "Rôle explicite différent du rôle attendu.",
                        with_example(
                            "Vérifier la sémantique et le repérage de cette zone ; "
                            "si l'élément joue bien son rôle habituel, retirer l'attribut role.",
                            attribute_fix_example(tag, remove_attributes=["role"]),
                        ),
                    )
                )
            elif role in {"banner", "navigation", "main", "contentinfo", "search"} or (expected and role is None):
                # Les éléments natifs ont un landmark implicite sous réserve du contexte.
                if tag.name in {"header", "footer"} and tag.find_parent(["article", "section", "aside", "nav", "main"]):
                    reviews.append(
                        finding(
                            tag,
                            soup,
                            "Landmark implicite potentiellement supprimé par l'imbrication.",
                            "Vérifier le rôle exposé et l'alternative d'évitement.",
                        )
                    )
            elif tag.find(["h1", "h2", "h3", "h4", "h5", "h6"]):
                continue
            else:
                reviews.append(
                    finding(
                        tag,
                        soup,
                        "Repérage ou évitement de la zone non démontré.",
                        with_example(
                            "Ajouter un landmark adapté, un titre ou un lien d'accès rapide.",
                            search_zone_example(tag),
                        ),
                    )
                )
        return result(self, len(zones), failures, reviews)
