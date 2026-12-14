"""
Interface des audits enregistrés.

- Page de résultats : bouton « Enregistrer l'audit » et fenêtre où l'on donne un nom.
- Page de préparation : bouton en haut à droite qui ouvre, sur la droite, le menu des
  audits enregistrés (ouvrir, renommer, supprimer).

L'ouverture d'un audit change de page : elle est branchée dans ui/app.py.
"""

from __future__ import annotations

from datetime import datetime

import gradio as gr

from accessi_code.service.saved_audits import SavedAuditStore, clean_name
from accessi_code.service.theme_summary import ThemeSummary
from accessi_code.ui.components.bouton_component import create_button

_store: SavedAuditStore | None = None

DUPLICATE_NAME_WARNING = (
    "⚠️ Un audit enregistré porte déjà ce nom. Les deux seront conservés : "
    "vous les distinguerez par leur date d'enregistrement."
)
EMPTY_LIST_MESSAGE = "Aucun audit enregistré pour l'instant. Après un audit, utilisez « Enregistrer l'audit »."


def get_store() -> SavedAuditStore:
    """Dossier des audits enregistrés, créé au premier usage."""
    global _store
    if _store is None:
        _store = SavedAuditStore()
    return _store


def format_date(moment: datetime) -> str:
    """Date affichée, par exemple « 10/12/2026 à 14:32 »."""
    return f"{moment:%d/%m/%Y à %H:%M}"


def date_line(moment: datetime) -> str:
    """Ligne non modifiable indiquant la date d'enregistrement."""
    return f"🕒 Enregistré le **{format_date(moment)}**"


def _hidden_message():
    """Prépare la mise à jour qui masque et efface le message.

    Returns:
        Résultat produit pour les données fournies.
    """
    return gr.update(value="", visible=False)


def _message(text: str):
    """Prépare la mise à jour qui affiche le message dans l’interface.

    Args:
        text: Texte sur lequel porte la vérification.

    Returns:
        Résultat produit pour les données fournies.
    """
    return gr.update(value=text, visible=True)


# ---------------------------------------------------------------------------
# Enregistrement (page de résultats)
# ---------------------------------------------------------------------------


def open_save_dialog(now: datetime | None = None):
    """
    Ouvre la fenêtre d'enregistrement. Sorties : fenêtre, titre, date, avertissement, erreur.

    La date est ajoutée automatiquement et n'est pas modifiable : seul le titre se saisit.
    """
    return (
        gr.update(visible=True),
        gr.update(value=""),
        gr.update(value=date_line(now or datetime.now())),
        _hidden_message(),
        _hidden_message(),
    )


def close_save_dialog():
    """Ferme la fenêtre d'enregistrement sans rien écrire."""
    return gr.update(visible=False)


def duplicate_name_warning(name: str | None):
    """Prévient (sans bloquer) quand le nom est déjà pris."""
    if get_store().name_exists(name or ""):
        return _message(DUPLICATE_NAME_WARNING)
    return _hidden_message()


def save_audit(name: str | None, summaries: tuple[ThemeSummary, ...], record: tuple | list | None):
    """
    Enregistre l'audit affiché. Sorties : fenêtre, erreur, message de confirmation.

    ``record`` contient les avertissements et la ligne de statistiques de l'audit.
    """
    if not summaries:
        return gr.skip(), _message("Aucun résultat à enregistrer."), gr.skip()
    if not clean_name(name):
        return gr.skip(), _message("Donnez un titre à l'audit pour l'enregistrer."), gr.skip()

    notices, stats = record if record else ([], "")
    try:
        entry = get_store().save(name or "", summaries, list(notices), stats)
    except OSError as error:
        return gr.skip(), _message(f"L'audit n'a pas pu être enregistré : {error}"), gr.skip()

    return (
        gr.update(visible=False),
        _hidden_message(),
        _message(
            f"✅ Audit enregistré sous « {entry.name} ». "
            "Retrouvez-le dans « Audits enregistrés » sur la page de préparation."
        ),
    )


def build_save_dialog():
    """
    Fenêtre d'enregistrement (à placer dans la page de résultats).

    Renvoie (fenêtre, champ du titre, date, avertissement, erreur, bouton annuler, bouton valider).
    """
    with gr.Column(visible=False, elem_id="save-audit-overlay") as dialog:
        with gr.Column(elem_id="save-audit-dialog"):
            gr.Markdown("## Enregistrer l'audit", elem_id="save-audit-title")
            name_input = gr.Textbox(
                label="Titre de l'audit",
                max_length=80,
                elem_id="save-audit-name",
            )
            # Date ajoutée automatiquement : affichée, mais pas modifiable.
            date = gr.Markdown("", elem_id="save-audit-date")
            warning = gr.Markdown("", visible=False, elem_id="save-audit-warning")
            error = gr.Markdown("", visible=False, elem_id="save-audit-error")
            with gr.Row(elem_id="save-audit-actions"):
                cancel_button = create_button("Annuler", variant="secondary", elem_id="save-audit-cancel")
                confirm_button = create_button("Enregistrer", variant="primary", elem_id="save-audit-confirm")
    return dialog, name_input, date, warning, error, cancel_button, confirm_button


# ---------------------------------------------------------------------------
# Menu des audits enregistrés (page de préparation)
# ---------------------------------------------------------------------------


def refresh_menu(selected: str | None = None):
    """
    Recharge la liste. Sorties : liste, message « aucun audit », actions,
    date de l'audit sélectionné, champ du titre, confirmation de suppression.
    """
    entries = get_store().entries()
    current = next((entry for entry in entries if entry.audit_id == selected), None)
    return (
        gr.update(
            choices=[(entry.label, entry.audit_id) for entry in entries],
            value=current.audit_id if current else None,
            visible=bool(entries),
        ),
        gr.update(visible=not entries),
        gr.update(visible=current is not None),
        gr.update(value=date_line(current.saved_at) if current else ""),
        gr.update(value=current.name if current else ""),
        gr.update(visible=False),
    )


def open_menu():
    """Ouvre le menu à droite avec la liste à jour. Sorties : menu, message, puis refresh_menu()."""
    return (gr.update(visible=True), _hidden_message(), *refresh_menu())


def close_menu():
    """Ferme le menu."""
    return gr.update(visible=False)


def select_audit(audit_id: str | None):
    """Sélection d'un audit : affiche ses actions. Sorties : message, puis refresh_menu()."""
    return (_hidden_message(), *refresh_menu(audit_id))


def rename_audit(audit_id: str | None, name: str | None):
    """Renomme l'audit sélectionné. Sorties : message, puis refresh_menu()."""
    if not audit_id:
        return (_message("Choisissez d'abord un audit."), *refresh_menu())
    store = get_store()
    name = clean_name(name)
    if not name:
        return (_message("Le titre est vide."), *refresh_menu(audit_id))

    others = [entry for entry in store.entries() if entry.audit_id != audit_id]
    duplicate = any(entry.name.casefold() == name.casefold() for entry in others)
    try:
        entry = store.rename(audit_id, name)
    except (OSError, ValueError, KeyError) as error:
        return (_message(f"L'audit n'a pas pu être renommé : {error}"), *refresh_menu())

    text = f"Audit renommé en « {entry.name} »."
    if duplicate:
        text += f"  \n{DUPLICATE_NAME_WARNING}"
    return (_message(text), *refresh_menu(audit_id))


def ask_delete():
    """Affiche la confirmation de suppression."""
    return gr.update(visible=True)


def cancel_delete():
    """Masque la confirmation de suppression."""
    return gr.update(visible=False)


def delete_audit(audit_id: str | None):
    """Supprime l'audit sélectionné. Sorties : message, puis refresh_menu()."""
    if not audit_id:
        return (_message("Choisissez d'abord un audit."), *refresh_menu())
    try:
        get_store().delete(audit_id)
    except (OSError, ValueError) as error:
        return (_message(f"L'audit n'a pas pu être supprimé : {error}"), *refresh_menu(audit_id))
    return (_message("Audit supprimé."), *refresh_menu())


def build_saved_audits_menu():
    """
    Bouton « Audits enregistrés » et menu latéral (à placer dans la page de préparation).

    Renvoie (menu, liste, bouton ouvrir, message) : l'ouverture d'un audit est
    branchée dans ui/app.py car elle change de page.
    """
    menu_button = create_button("📂 Audits enregistrés", variant="secondary", elem_id="saved-audits-button")

    with gr.Column(visible=False, elem_id="saved-audits-drawer") as menu:
        with gr.Row(elem_id="saved-audits-header"):
            gr.Markdown("## Audits enregistrés", elem_id="saved-audits-title")
            close_button = create_button("✕ Fermer", variant="secondary", elem_id="saved-audits-close")
        gr.Markdown(
            f"Enregistrés dans : `{get_store().directory}`",
            elem_id="saved-audits-folder",
        )
        empty_message = gr.Markdown(EMPTY_LIST_MESSAGE, elem_id="saved-audits-empty")
        audits_list = gr.Radio(
            choices=[],
            label="Choisissez un audit",
            elem_id="saved-audits-list",
        )
        with gr.Column(visible=False, elem_id="saved-audits-actions") as actions:
            open_button = create_button("Ouvrir l'audit", variant="primary", elem_id="saved-audits-open")
            # Seul le titre se modifie ; la date d'enregistrement est affichée à part.
            saved_date = gr.Markdown("", elem_id="saved-audits-date")
            rename_input = gr.Textbox(label="Titre de l'audit", max_length=80, elem_id="saved-audits-rename-input")
            with gr.Row(elem_id="saved-audits-edit-actions"):
                rename_button = create_button("Renommer", variant="secondary", elem_id="saved-audits-rename")
                delete_button = create_button("Supprimer", variant="secondary", elem_id="saved-audits-delete")
            with gr.Column(visible=False, elem_id="saved-audits-delete-confirm") as delete_confirm:
                gr.Markdown("**Supprimer définitivement cet audit ?** Cette action est irréversible.")
                with gr.Row():
                    cancel_delete_button = create_button(
                        "Annuler", variant="secondary", elem_id="saved-audits-delete-cancel"
                    )
                    confirm_delete_button = create_button(
                        "Supprimer définitivement", variant="danger", elem_id="saved-audits-delete-confirm-button"
                    )
        message = gr.Markdown("", visible=False, elem_id="saved-audits-message")

    menu_outputs = [audits_list, empty_message, actions, saved_date, rename_input, delete_confirm]

    menu_button.click(
        fn=open_menu,
        outputs=[menu, message, *menu_outputs],
        show_progress="hidden",
    )
    close_button.click(fn=close_menu, outputs=[menu], show_progress="hidden")
    audits_list.input(
        fn=select_audit,
        inputs=[audits_list],
        outputs=[message, *menu_outputs],
        show_progress="hidden",
    )
    rename_button.click(
        fn=rename_audit,
        inputs=[audits_list, rename_input],
        outputs=[message, *menu_outputs],
        show_progress="hidden",
    )
    delete_button.click(fn=ask_delete, outputs=[delete_confirm], show_progress="hidden")
    cancel_delete_button.click(fn=cancel_delete, outputs=[delete_confirm], show_progress="hidden")
    confirm_delete_button.click(
        fn=delete_audit,
        inputs=[audits_list],
        outputs=[message, *menu_outputs],
        show_progress="hidden",
    )

    return menu, audits_list, open_button, message
