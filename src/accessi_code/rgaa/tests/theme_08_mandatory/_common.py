"""Exemples courts de correction HTML pour les éléments obligatoires."""


def html_example(recommendation: str, before: str, after: str) -> str:
    """Prépare un exemple de correction avec la balise HTML avant et après modification.

    Args:
        recommendation: Recommandation destinée à la personne qui corrige le problème.
        before: Texte associé à « before ».
        after: Texte associé à « after ».

    Returns:
        Texte prêt à être utilisé par l’appelant.
    """
    example = f"{recommendation}\nAvant : {before}\nAprès : {after}"
    # Le rapport limite la longueur des recommandations affichées.
    if len(" ".join(example.split())) > 300:
        return recommendation
    return example
