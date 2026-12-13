"""The building blocks that every rule uses."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from app.snapshot import PageElement, Snapshot

Severity = Literal["critical", "serious", "moderate"]


@dataclass(frozen=True)
class Criterion:
    """One success criterion of WCAG, the international accessibility guideline."""

    criterion: str
    name: str
    level: Literal["A", "AA", "AAA"]
    page: str

    @property
    def url(self) -> str:
        return f"https://www.w3.org/WAI/WCAG22/Understanding/{self.page}.html"


NON_TEXT_CONTENT = Criterion("1.1.1", "Non-text Content", "A", "non-text-content")
INFO_AND_RELATIONSHIPS = Criterion("1.3.1", "Info and Relationships", "A", "info-and-relationships")
CONTRAST = Criterion("1.4.3", "Contrast (Minimum)", "AA", "contrast-minimum")
RESIZE_TEXT = Criterion("1.4.4", "Resize Text", "AA", "resize-text")
PAGE_TITLED = Criterion("2.4.2", "Page Titled", "A", "page-titled")
FOCUS_ORDER = Criterion("2.4.3", "Focus Order", "A", "focus-order")
LINK_PURPOSE = Criterion("2.4.4", "Link Purpose (In Context)", "A", "link-purpose-in-context")
TARGET_SIZE = Criterion("2.5.8", "Target Size (Minimum)", "AA", "target-size-minimum")
LANGUAGE_OF_PAGE = Criterion("3.1.1", "Language of Page", "A", "language-of-page")
NAME_ROLE_VALUE = Criterion("4.1.2", "Name, Role, Value", "A", "name-role-value")


@dataclass(frozen=True)
class ContrastFacts:
    foreground: str
    background: str
    ratio: float
    required: float
    suggested_foreground: str


@dataclass(frozen=True)
class Finding:
    """One element that has a problem, or that a person should look at."""

    message: str
    selector: str
    html: str
    element: PageElement | None = None
    contrast: ContrastFacts | None = None
    needs_review: bool = False


def finding(element: PageElement, message: str, **details) -> Finding:
    if element.exposed and not element.on_screen:
        message += " It is not visible on the screen, but screen readers still find it."
    return Finding(message, element.selector, element.html, element, **details)


def page_finding(page: Snapshot, message: str) -> Finding:
    """A problem of the whole page, not of one element."""
    return Finding(message, "html", page.root_html)


@dataclass(frozen=True)
class Rule:
    """What we look for, why it matters, and the function that looks for it."""

    id: str
    title: str
    severity: Severity
    wcag: tuple[Criterion, ...]
    description: str
    who_is_affected: str
    how_to_fix: str
    example_before: str
    example_after: str
    check: Callable[[Snapshot], list[Finding]]
    best_practice: bool = False
