"""Catalogue DINUM du RGAA 4.1.2 et couverture des contrôles de l’extension."""

import json
import re
from pathlib import Path

from accessi_code.rgaa.criteria_info import CRITERIA, RGAA_METHOD_URL

VERSION = "4.1.2"
AUTOMATIC_TESTS = frozenset(
    """
1.1.1 1.1.2 1.1.3 1.1.5 1.1.6 1.1.7 1.1.8
2.1.1 3.2.1 3.2.2 3.2.3 3.2.4 3.2.5
4.3.1 5.6.1 5.6.2 5.6.3 5.6.4
6.2.1 8.3.1 8.4.1 8.5.1 8.10.1 8.10.2
9.1.1 9.1.3 9.3.1 9.3.2 9.3.3 11.1.1 11.1.2 12.6.1
""".split()
)
# Les contrôles DOM complètent l'inspection de 7.1.1. Ils ne testent pas à eux seuls
# la restitution des composants par les technologies d'assistance.
BROWSER_RULES = {
    "button-name": ("7.1.1", "Le navigateur n’a pas identifié de nom accessible pour ce bouton."),
    "aria-valid-attr": ("7.1.1", "Un attribut ARIA du composant est inconnu."),
    "aria-valid-attr-value": ("7.1.1", "Un attribut ARIA du composant contient une valeur invalide."),
    "duplicate-id-aria": ("7.1.1", "Un identifiant référencé par ARIA ou par une étiquette est dupliqué."),
}
AI_CRITERIA = frozenset("1.3 3.1 6.1 8.6 9.1 11.2 11.10".split())
AUTOMATIC_CRITERIA = {test.rsplit(".", 1)[0] for test in AUTOMATIC_TESTS} | {"7.1"}


def plain(text: str) -> str:
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text).replace("`", "")


def paragraphs(items: list) -> list[str]:
    result = []
    for item in items:
        if isinstance(item, str):
            result.append(plain(item.removeprefix("- ")))
        else:
            for block in item.values():
                result.extend(paragraphs(block))
    return result


def _catalog() -> dict:
    raw = json.loads(Path(__file__).with_name(f"rgaa-{VERSION}.json").read_text(encoding="utf-8"))
    themes = []
    for theme in raw["topics"]:
        criteria = []
        for row in theme["criteria"]:
            criterion = row["criterium"]
            ref = f"{theme['number']}.{criterion['number']}"
            tests = [
                {"id": f"{ref}.{number}", "conditions": [plain(text) for text in paragraphs]}
                for number, paragraphs in criterion["tests"].items()
            ]
            methods = (ref in AUTOMATIC_CRITERIA, ref in AI_CRITERIA)
            method = {
                (True, True): "hybrid",
                (True, False): "automatic",
                (False, True): "ai",
                (False, False): "manual",
            }[methods]
            criteria.append(
                {
                    "id": ref,
                    "title": plain(criterion["title"]),
                    "themeId": str(theme["number"]),
                    "impact": CRITERIA[ref].impact,
                    "tests": tests,
                    "particularCases": paragraphs(criterion.get("particularCases", [])),
                    "technicalNotes": paragraphs(criterion.get("technicalNote", [])),
                    "method": method,
                    "officialReference": f"{RGAA_METHOD_URL}#{ref}",
                }
            )
        themes.append({"id": str(theme["number"]), "title": theme["topic"], "criteria": criteria})
    return {"version": VERSION, "themes": themes}


CATALOG = _catalog()
