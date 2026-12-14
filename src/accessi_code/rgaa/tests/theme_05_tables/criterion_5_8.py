from __future__ import annotations

from bs4 import BeautifulSoup, Tag

from accessi_code.analysis.location import location_fields
from accessi_code.analysis.tables import (
    find_tables,
    get_row_cells,
    get_table_rows,
    is_header_cell,
)
from accessi_code.models.audit_context import AuditContext
from accessi_code.models.capabilities import Capability
from accessi_code.models.result import (
    Finding,
    TestResult,
    TestStatus,
)
from accessi_code.rgaa.base import RGAATest


class Test581(RGAATest):
    """Contrôle 5.8.1, rattaché à ce critère du RGAA. Chaque tableau de mise en forme ne doit pas utiliser
    d’éléments propres aux tableaux de données. Cette règle est-elle respectée ?
    """

    test_id = "5.8.1"
    criterion_id = "5.8"

    required_capabilities = frozenset(
        {
            Capability.DOM,
        }
    )

    async def run(
        self,
        context: AuditContext,
        services=None,
    ) -> TestResult:
        """Exécute le contrôle 5.8.1 sur la page auditée et rassemble ses observations.

        Args:
            context: Contexte d’audit contenant la page et les ressources disponibles.
            services: Services d’audit facultatifs, notamment les analyseurs utilisés par ce contrôle.

        Returns:
            Statut du contrôle, résumé et observations utiles pour le rapport.

        Raises:
            ValueError: Le test 5.8.1 nécessite un DOM.
        """
        if not isinstance(
            context.dom,
            BeautifulSoup,
        ):
            raise ValueError("Le test 5.8.1 nécessite un DOM.")

        soup = context.dom

        tables = find_tables(soup)

        if not tables:
            return TestResult(
                self.test_id,
                self.criterion_id,
                TestStatus.NOT_APPLICABLE,
                "Aucun tableau détecté.",
            )

        layout_tables = []
        for table in tables:
            if not self._is_data_table(table):
                layout_tables.append(table)

        if not layout_tables:
            return TestResult(
                self.test_id,
                self.criterion_id,
                TestStatus.NOT_APPLICABLE,
                "Aucun tableau de mise en forme détecté.",
                metadata={
                    "total_tables": len(tables),
                },
            )

        findings: list[Finding] = []
        compliant_layout_tables = 0

        for table_index, table in enumerate(layout_tables):
            is_compliant, violations = self._check_layout_table_compliance(table)

            if is_compliant:
                compliant_layout_tables += 1
            else:
                table_id = table.get("id")
                if isinstance(table_id, str) and table_id.strip():
                    element = f"#{table_id}"
                else:
                    element = f"table[index={table_index}]"

                findings.append(
                    Finding(
                        element=element,
                        **location_fields(table),
                        message=self._format_violations_message(violations),
                        recommendation=self._get_recommendation(violations),
                    )
                )

        if compliant_layout_tables == len(layout_tables):
            status = TestStatus.PASS
            summary = f"{len(layout_tables)} tableau(x) de mise en forme, tous conformes."
        else:
            status = TestStatus.FAIL
            summary = f"{len(layout_tables)} tableau(x) de mise en forme, {len(findings)} non conforme(s)."

        return TestResult(
            self.test_id,
            self.criterion_id,
            status,
            summary,
            findings=findings,
            tested_elements=len(layout_tables),
            metadata={
                "total_tables": len(tables),
                "layout_tables": len(layout_tables),
                "compliant_layout_tables": compliant_layout_tables,
            },
        )

    def _is_data_table(self, table: Tag) -> bool:
        """
        Détermine si un tableau est un tableau de données (heuristique).

        - role="presentation" ou role="none" : tableau de mise en forme ;
        - sinon, tableau de données s'il possède une ligne entière d'en-têtes
          ou une colonne entière d'en-têtes (sur au moins deux lignes).

        Une cellule d'en-tête isolée ne suffit pas : c'est justement l'erreur
        recherchée dans un tableau de mise en forme.
        """
        role = str(table.get("role", "")).strip().lower()
        if role in {"presentation", "none"}:
            return False

        rows = [cells for cells in (get_row_cells(row) for row in get_table_rows(table)) if cells]

        if any(all(is_header_cell(cell) for cell in cells) for cells in rows):
            return True

        return len(rows) >= 2 and all(is_header_cell(cells[0]) for cells in rows)

    def _check_layout_table_compliance(self, table: Tag) -> tuple[bool, list[str]]:
        """
        Vérifie la conformité d'un tableau de mise en forme selon le critère 5.8.
        Retourne un tuple (est_conforme, liste_des_violations).
        """
        violations = []

        summary = table.get("summary")
        if summary is not None and isinstance(summary, str) and summary.strip() != "":
            violations.append("l'attribut summary n'est pas vide")

        forbidden_selectors = ["caption", "th", "thead", "tfoot", '[role="rowheader"]', '[role="columnheader"]']

        for selector in forbidden_selectors:
            if table.select_one(selector):
                if selector == "caption":
                    violations.append("contient un élément <caption>")
                elif selector == "th":
                    violations.append("contient un élément <th>")
                elif selector == "thead":
                    violations.append("contient un élément <thead>")
                elif selector == "tfoot":
                    violations.append("contient un élément <tfoot>")
                elif selector == '[role="rowheader"]':
                    violations.append("contient un élément avec role='rowheader'")
                elif selector == '[role="columnheader"]':
                    violations.append("contient un élément avec role='columnheader'")

        rows = get_table_rows(table)
        for row in rows:
            cells = get_row_cells(row)
            for cell in cells:
                if cell.name == "td":
                    scope = cell.get("scope")
                    if scope is not None and isinstance(scope, str) and scope.strip() != "":
                        violations.append("une cellule <td> possède l'attribut scope")
                        break  # Une seule violation de ce type suffit

                    headers = cell.get("headers")
                    if headers is not None:
                        if isinstance(headers, str) and headers.strip() != "":
                            violations.append("une cellule <td> possède l'attribut headers")
                            break
                        elif isinstance(headers, list) and len(headers) > 0:
                            violations.append("une cellule <td> possède l'attribut headers")
                            break

                    axis = cell.get("axis")
                    if axis is not None and isinstance(axis, str) and axis.strip() != "":
                        violations.append("une cellule <td> possède l'attribut axis")
                        break

            if violations:
                break

        return len(violations) == 0, violations

    def _format_violations_message(self, violations: list[str]) -> str:
        """Formate la liste des violations en un message lisible."""
        if not violations:
            return ""

        if len(violations) == 1:
            return violations[0]

        return " ; ".join(violations)

    def _get_recommendation(self, violations: list[str]) -> str:
        """Génère une recommandation basée sur les violations trouvées."""
        if not violations:
            return ""

        specific_recos = []

        table_violations = [v for v in violations if not v.startswith("une cellule <td>")]
        if table_violations:
            specific_recos.append("Supprimer les éléments et attributs interdits du tableau de mise en forme")

        cell_violations = [v for v in violations if v.startswith("une cellule <td>")]
        if cell_violations:
            specific_recos.append("Supprimer les attributs scope, headers et axis des cellules <td>")

        if specific_recos:
            return " ; ".join(specific_recos)

        return "Supprimer tous les éléments et attributs propres aux tableaux de données du tableau de mise en forme"
