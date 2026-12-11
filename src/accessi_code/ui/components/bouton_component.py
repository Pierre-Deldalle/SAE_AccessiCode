"""
Crée un composant bouton réutilisable pour l'interface Gradio.

Tous les boutons d'action passent par create_button() : ils reçoivent les classes
de la charte commune (ui/styles/global.css), pour un même aspect sur toute l'application.
"""

from typing import Literal

import gradio as gr

ButtonVariant = Literal["primary", "secondary", "danger"]

# Variante Gradio correspondant à chaque variante de la charte.
_GRADIO_VARIANTS: dict[str, str] = {"primary": "primary", "secondary": "secondary", "danger": "stop"}


def button_classes(variant: ButtonVariant, extra: list[str] | None = None) -> list[str]:
    """Classes CSS de la charte : ac-btn et ac-btn-<variante>."""
    if variant not in _GRADIO_VARIANTS:
        raise ValueError(f"Variante de bouton inconnue : {variant!r}")
    return ["ac-btn", f"ac-btn-{variant}", *(extra or [])]


def create_button(
    text: str,
    *,
    variant: ButtonVariant = "secondary",
    elem_id: str | None = None,
    elem_classes: list[str] | None = None,
) -> gr.Button:
    """
    Retourne un bouton Gradio aux couleurs de la charte.

    variant : « primary » (action principale, fond bleu), « secondary »
    (contour bleu) ou « danger » (suppression définitive, rouge).
    """
    return gr.Button(
        value=text,
        variant=_GRADIO_VARIANTS[variant] if variant in _GRADIO_VARIANTS else variant,
        # Permet de cibler le bouton dans le CSS (taille, position).
        elem_id=elem_id,
        elem_classes=button_classes(variant, elem_classes),
    )
