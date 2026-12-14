import re
from string import Formatter

_NAMED_FIELD = re.compile(r"\{\{(\w+)\}\}|\{(\w+)\}")


def normalize_prompt_template(template: str, required_variables: tuple[str, ...]) -> str:
    """Conserve les variables déclarées et échappe les accolades littérales."""
    parts: list[str] = []
    # Des fermetures adjacentes peuvent terminer deux objets JSON imbriqués.
    openings: list[int] = []
    start = 0

    while start < len(template):
        char = template[start]
        pair = template[start : start + 2]
        if char == "{":
            field = _NAMED_FIELD.match(template, start)
            if field:
                name = field[1] or field[2]
                if name.isidentifier():
                    parts.append(f"{{{name}}}" if name in required_variables else field[0])
                    start = field.end()
                    continue

            width = 2 if pair == "{{" else 1
            openings.append(width)
            parts.append("{{")
            start += width
        elif char == "}":
            width = openings.pop() if openings else 2
            parts.append("}}")
            start += 2 if width == 2 and pair == "}}" else 1
        else:
            parts.append(char)
            start += 1

    return "".join(parts)


def validate_prompt_template(template: str, required_variables: tuple[str, ...], *, task_name: str) -> None:
    """Vérifie les champs de formatage du gabarit et les variables requises par la tâche.

    Args:
        template: Gabarit contenant les variables remplacées lors de l’appel.
        required_variables: Noms des variables qui doivent figurer dans le gabarit.
        task_name: Nom de la tâche dans le registre d’évaluation.

    Raises:
        ValueError: Un prompt candidat ne peut pas être vide.
    """
    if not template.strip():
        raise ValueError("Un prompt candidat ne peut pas être vide.")

    try:
        variables = set()
        for _, field, format_spec, conversion in Formatter().parse(template):
            if field is None:
                continue
            if field not in required_variables or format_spec or conversion:
                raise ValueError(f"Variable ou format non autorisé : {field!r}.")
            variables.add(field)
    except ValueError as error:
        raise ValueError(f"Le prompt {task_name} est invalide : {error}") from error

    missing = [f"{{{name}}}" for name in required_variables if name not in variables]
    if missing:
        raise ValueError(f"Le prompt {task_name} n'utilise pas les variables obligatoires : {', '.join(missing)}.")
