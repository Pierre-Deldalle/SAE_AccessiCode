"""Validation des données navigateur et adaptation au contexte du moteur."""

import base64
import re
from io import BytesIO
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID

from bs4 import BeautifulSoup
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from accessi_code.models.audit_context import AuditContext
from accessi_code.models.color_style import TextContrastSample

Short = Annotated[str, StringConstraints(max_length=300)]
Ref = Annotated[int, Field(ge=1, le=5000)]
Coordinate = Annotated[float, Field(ge=-1000000, le=1000000, allow_inf_nan=False)]
RGB = Annotated[str, StringConstraints(pattern=r"^rgb\(\d{1,3}, \d{1,3}, \d{1,3}\)$")]
ATTRS = frozenset(
    "id for headers scope role lang xml:lang dir title alt tabindex hidden type href xlink:href src "
    "disabled required checked multiple controls muted autoplay kind colspan rowspan autocomplete "
    "label placeholder open ismap usemap longdesc xmlns".split()
)
REFERENCES = frozenset(
    "for headers aria-activedescendant aria-controls aria-describedby aria-details "
    "aria-errormessage aria-flowto aria-labelledby aria-owns".split()
)
EXCLUDED = frozenset("script style template noscript meta link base".split())
LIMITS = {
    "frames": "Le contenu interne des cadres n’a pas été inspecté, y compris les cadres interorigines.",
    "shadow": "Le contenu des racines Shadow DOM n’a pas été inspecté. Les racines fermées sont indétectables.",
    "truncated": "La limite de collecte a été atteinte. Des éléments du document peuvent manquer.",
    "screenshot": "La capture du viewport a échoué ou n’a pas pu être vérifiée.",
    "browser_checks": "Les contrôles complémentaires exécutés dans le navigateur n’ont pas abouti.",
    "changed": "Le DOM a changé pendant les contrôles complémentaires. Leurs résultats ont été écartés.",
}
PERSONAL = re.compile(
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?<!\d)(?:\d[ .-]?){8,}(?!\d)|"
    r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30}\b|\b[A-Za-z0-9_-]{32,}\b",
    re.IGNORECASE,
)


def redact(value: str) -> str:
    return PERSONAL.sub("[masqué]", value)


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Contrast(Payload):
    color: RGB
    background: RGB
    size: Annotated[float, Field(gt=0, le=1024)]
    weight: Annotated[int, Field(ge=1, le=1000)]


class Node(Payload):
    ref: Ref
    parent: Ref | None = None
    tag: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,40}$")]
    selector: Annotated[str, StringConstraints(max_length=700, pattern=r"^[a-z0-9(): >-]*$")] = ""
    attrs: dict[str, Short] = Field(default_factory=dict, max_length=70)
    text: Short = ""
    visible: bool = False
    tab_index: Annotated[int, Field(ge=-32768, le=32767)] = -1
    rect: tuple[Coordinate, Coordinate, Coordinate, Coordinate] | None = None
    contrast: Contrast | None = None

    @field_validator("attrs")
    @classmethod
    def safe_attrs(cls, value: dict[str, str]) -> dict[str, str]:
        safe = {}
        for key, text in value.items():
            if key in {"aria-valuetext", "aria-valuenow"} or (
                key not in ATTRS and not re.fullmatch(r"aria-[a-z][a-z-]{0,30}", key)
            ):
                raise ValueError("Attribut exclu de la collecte")
            if key in {"href", "xlink:href", "src", "longdesc"} and text not in {"", "#resource", "#"}:
                raise ValueError("Destination non autorisée")
            if key in REFERENCES or key in {"id", "usemap"}:
                if not re.fullmatch(r"#?(?:r\d{1,6}(?: r\d{1,6})*)?", text):
                    raise ValueError("Référence DOM non anonymisée")
            safe[key] = redact(text)
        return safe

    @field_validator("text")
    @classmethod
    def safe_text(cls, value: str) -> str:
        return redact(value)


class BrowserCheck(Payload):
    rule: Literal["button-name", "aria-valid-attr", "aria-valid-attr-value", "duplicate-id-aria"]
    ref: Ref
    attribute: Annotated[str, StringConstraints(pattern=r"^(id|aria-[a-z][a-z-]{0,30})$")] | None = None


class Snapshot(Payload):
    id: UUID
    url: Annotated[str, StringConstraints(max_length=1800)]
    title: Short
    mode: Literal["quick", "full"]
    retain: bool
    collection_ms: Annotated[int, Field(ge=0, le=75_000)] = 0
    nodes: list[Node] = Field(min_length=1, max_length=5000)
    checks: list[BrowserCheck] = Field(default_factory=list, max_length=100)
    limitations: list[Literal["frames", "shadow", "truncated", "screenshot", "browser_checks", "changed"]] = Field(
        default_factory=list, max_length=6
    )
    screenshot: Annotated[str, StringConstraints(max_length=1_500_000)] | None = None
    viewport: tuple[Annotated[int, Field(ge=1, le=10000)], Annotated[int, Field(ge=1, le=10000)]]

    @field_validator("url")
    @classmethod
    def safe_url(cls, value: str) -> str:
        url = urlsplit(value)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
            raise ValueError("Adresse HTTP(S) invalide")
        return urlunsplit((url.scheme, url.netloc, redact(url.path), "", ""))

    @field_validator("title")
    @classmethod
    def safe_title(cls, value: str) -> str:
        return redact(value)

    @model_validator(mode="after")
    def validate_tree(self):
        if self.screenshot and self.mode != "full":
            raise ValueError("Une capture est réservée à l’analyse complète")
        if self.nodes[0].tag != "html" or self.nodes[0].parent is not None:
            raise ValueError("Racine du document absente")
        depths: dict[int, int] = {}
        for node in self.nodes:
            if node.ref in depths or node.tag in EXCLUDED or (depths and node.parent not in depths):
                raise ValueError("Arborescence DOM invalide")
            depths[node.ref] = depths.get(node.parent, 0) + 1
            if depths[node.ref] > 120:
                raise ValueError("Arborescence DOM trop profonde")
        nodes = {node.ref: node for node in self.nodes}
        for check in self.checks:
            if check.ref not in nodes or (check.attribute and check.attribute not in nodes[check.ref].attrs):
                raise ValueError("Référence de contrôle inconnue")
        return self


def context_from_snapshot(snapshot: Snapshot) -> AuditContext:
    dom = BeautifulSoup("", "html.parser")
    tags = {}
    samples = []
    for node in snapshot.nodes:
        tag = dom.new_tag(node.tag, attrs=node.attrs)
        tag.sourceline = node.ref
        tags.get(node.parent, dom).append(tag)
        tags[node.ref] = tag
        if node.text and node.tag not in {"input", "textarea", "select", "option"}:
            tag.append(node.text)
        if node.contrast and node.visible and node.text:
            style = node.contrast
            samples.append(
                TextContrastSample(
                    element=str(node.ref),
                    text=node.text,
                    color=style.color,
                    background_color=style.background,
                    font_size_px=style.size,
                    font_weight=style.weight,
                )
            )
    return AuditContext(
        audit_id=str(snapshot.id),
        workspace_path=Path("."),
        dom=dom,
        text_contrast_samples=samples,
        text_contrast_extraction_attempted=True,
    )


def screenshot_bytes(value: str | None) -> bytes | None:
    if not value:
        return None
    try:
        image_bytes = base64.b64decode(value, validate=True)
        with Image.open(BytesIO(image_bytes), formats=["JPEG"]) as image:
            if image.width > 1600 or image.height > 1200:
                return None
            image.load()
            clean = BytesIO()
            image.convert("RGB").save(clean, "JPEG", quality=78)
            return clean.getvalue()
    except ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError:
        return None
