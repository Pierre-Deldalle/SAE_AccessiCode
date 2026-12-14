import re
import unicodedata
from typing import Any

_LANGUAGE_TAG = r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*"
_MARKED_TAG = re.compile(
    rf"""\blang\s*=\s*["'`]?({_LANGUAGE_TAG})(?![\w-])"""
    rf"""|["'`«]\s*({_LANGUAGE_TAG})\s*["'`»]"""
    rf"""|\b(?:utiliser|déclarer|indiquer|choisir|code(?: de langue)?)\s*[:=]?\s*({_LANGUAGE_TAG})"""
    r"""(?=\s*(?:$|[.,;:»"'`)]|comme\b|pour\b|à la place\b))""",
    re.IGNORECASE,
)


def _words(text: str) -> str:
    """Normalise casse, accents et ponctuation pour comparer des expressions complètes.

    Args:
        text: Texte sur lequel porte la vérification.

    Returns:
        Texte prêt à être utilisé par l’appelant.
    """
    folded = unicodedata.normalize("NFKD", text.casefold())
    return " " + " ".join(re.findall(r"\w+", "".join(ch for ch in folded if not unicodedata.combining(ch)))) + " "


def _terms(value: Any) -> bool:
    """Vérifie que la valeur est une liste d’expressions textuelles exploitables.

    Args:
        value: Valeur à normaliser, valider ou convertir.

    Returns:
        Vrai si la condition décrite est satisfaite, faux sinon.
    """
    return isinstance(value, list) and all(isinstance(term, str) and _words(term).strip() for term in value)


def _grade(expected: Any, actual: Any) -> str:
    """Qualifie la suggestion selon l’abstention attendue, les faits annotés ou le code de langue.

    Args:
        expected: Référence annotée ou résultat que le scénario doit obtenir.
        actual: Réponse effectivement obtenue après l’appel à l’analyseur.

    Returns:
        Texte prêt à être utilisé par l’appelant.

    Raises:
        ValueError: Annotation suggestion invalide.
    """
    if expected is not None:
        if not isinstance(expected, dict) or set(expected) - {"facts", "forbidden", "code"}:
            raise ValueError("Annotation suggestion invalide.")
        facts = expected.get("facts", [])
        forbidden = expected.get("forbidden", [])
        code = expected.get("code")
        if (
            not isinstance(facts, list)
            or any(not _terms(aliases) or not aliases for aliases in facts)
            or not _terms(forbidden)
            or ("code" in expected and (not isinstance(code, str) or not re.fullmatch(_LANGUAGE_TAG, code)))
            or not (facts or code)
        ):
            raise ValueError("Une suggestion attendue requiert des faits ou un code de langue.")

    text = actual.strip() if isinstance(actual, str) else ""
    if expected is None:
        return "unexpected" if text else "abstained"
    if not text:
        return "missing"

    normalized = _words(text)
    if any(_words(term) in normalized for term in forbidden):
        return "incorrect"
    if any(not any(_words(term) in normalized for term in aliases) for aliases in facts):
        return "incorrect"
    if code:
        bare = text.strip().rstrip(".").lower()
        tags = {tag.lower() for groups in _MARKED_TAG.findall(text) for tag in groups if tag}
        if bare != code and tags != {code}:
            return "incorrect"
    return "correct"


def grade_suggestions(expected: dict[str, Any], actual: dict[str, Any]) -> dict[int, str]:
    """Note les corrections annotées, par indice d'élément dans chaque lot.

    Un champ absent ignore l'élément et null attend une abstention. Un objet
    accepte un code de langue et/ou un ensemble de faits, chacun exprimable
    par plusieurs formulations, avec des formulations contradictoires facultatives.
    """
    expected_items = expected.get("items", [expected])
    actual_items = actual.get("items", [actual])
    grades = {}
    for index, item in enumerate(expected_items):
        if not isinstance(item, dict) or "suggestion" not in item:
            continue
        reply = actual_items[index] if index < len(actual_items) else {}
        explanation = reply.get("explanation") or ""
        if not reply or explanation.startswith(("L'élément est absent de la réponse", "Réponse de l'IA mal formée")):
            grades[index] = "unavailable"
        else:
            grades[index] = _grade(item["suggestion"], reply.get("suggestion"))
    return grades
