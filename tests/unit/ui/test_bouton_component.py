import pytest

from accessi_code.ui.components.bouton_component import button_classes, create_button


def test_button_classes_follow_chart():
    """Verify the button classes follow chart scenario."""
    assert button_classes("primary") == ["ac-btn", "ac-btn-primary"]
    assert button_classes("secondary", ["extra"]) == ["ac-btn", "ac-btn-secondary", "extra"]


def test_unknown_variant_refused():
    """Verify the unknown variant refused scenario."""
    with pytest.raises(ValueError):
        button_classes("huge")


def test_danger_uses_gradio_stop_variant():
    """Verify that danger uses gradio stop variant."""
    button = create_button("Supprimer", variant="danger")

    assert button.variant == "stop"
    assert "ac-btn-danger" in button.elem_classes
