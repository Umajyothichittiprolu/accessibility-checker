from app.rules.base import (
    INFO_AND_RELATIONSHIPS,
    NAME_ROLE_VALUE,
    Finding,
    Rule,
    finding,
)
from app.snapshot import PageElement, Reference, Snapshot

# These give an element its name or description, so a broken one always loses information.
NAMING_ATTRIBUTES = ("for", "aria-labelledby", "aria-describedby")


def is_closed_widget(element: PageElement) -> bool:
    """Closed menus and unselected tabs often add the element they control only when opened."""
    attributes = element.attributes
    return (
        attributes.get("aria-expanded") == "false"
        or attributes.get("aria-selected") == "false"
        or "aria-haspopup" in attributes
    )


def check_reference(element: PageElement, reference: Reference) -> Finding | None:
    name = f'{reference.attribute}="{reference.id[:60]}"'
    if reference.matches > 1:
        message = f"{name} is not clear: {reference.matches} elements have this id."
        return finding(element, message)
    if reference.matches == 1 or is_closed_widget(element):
        return None
    message = f"{name} points to an id that is not on the page."
    # The other attributes may point to something that a script adds later.
    return finding(element, message, needs_review=reference.attribute not in NAMING_ATTRIBUTES)


def check(page: Snapshot) -> list[Finding]:
    return [
        found
        for element in page.elements
        if element.exposed
        for reference in element.references
        if (found := check_reference(element, reference))
    ]


RULE = Rule(
    id="duplicate-id-aria",
    title="References between elements must work",
    severity="serious",
    wcag=(INFO_AND_RELATIONSHIPS, NAME_ROLE_VALUE),
    description=(
        "A label or an ARIA attribute points to another element by its id, but that id "
        "is missing or used more than once. The connection is broken or goes to the wrong place."
    ),
    who_is_affected=(
        "People who use a screen reader miss a label or a hint, "
        "or hear one that belongs to another element."
    ),
    how_to_fix="Give the element you point to an id that appears only once on the page.",
    example_before='<label for="mail">Email</label>\n<input id="email">',
    example_after='<label for="email">Email</label>\n<input id="email">',
    check=check,
)
