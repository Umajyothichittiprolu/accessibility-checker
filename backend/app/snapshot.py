"""The facts about a page that snapshot.js collects, as Python types.

The page is untrusted, so Pydantic checks the shape of everything that comes back from it.
"""

from pathlib import Path

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

SNAPSHOT_SCRIPT = Path(__file__).with_name("snapshot.js").read_text(encoding="utf-8")


class Facts(BaseModel):
    """Python names in snake_case, JavaScript names in camelCase."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Box(Facts):
    x: float
    y: float
    width: float
    height: float


class NameParts(Facts):
    """Every place an accessible name can come from. Empty text when there is none."""

    labelledby: str = ""
    aria_label: str = ""
    label: str = ""
    value: str = ""
    content: str = ""


class Reference(Facts):
    """An attribute that points to the id of another element."""

    attribute: str
    id: str
    matches: int


class Layer(Facts):
    """What one element paints behind the text."""

    background: tuple[float, float, float, float]
    opacity: float
    image: bool


class TextFacts(Facts):
    color: tuple[float, float, float, float]
    font_size: float
    font_weight: float
    layers: list[Layer]  # from the text outwards to the page itself
    overlaps: bool
    effects: bool
    inactive: bool


class TargetFacts(Facts):
    box: Box
    fixed: bool
    in_sentence: bool
    browser_look: bool
    inactive: bool


class PageElement(Facts):
    tag: str
    selector: str
    html: str
    attributes: dict[str, str]
    exposed: bool  # a screen reader can reach it
    on_screen: bool  # a person looking at the page can see it
    inside_control: bool
    box: Box
    name: NameParts | None
    references: list[Reference]
    text: TextFacts | None
    target: TargetFacts | None

    @property
    def role(self) -> str:
        return self.attributes.get("role", "").strip().lower()


class Viewport(Facts):
    content: str
    html: str
    selector: str


class Snapshot(Facts):
    content_type: str
    title: str
    lang: str | None
    root_html: str
    viewports: list[Viewport]
    elements: list[PageElement]
