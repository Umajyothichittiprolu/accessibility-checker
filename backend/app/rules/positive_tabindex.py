from app.rules.base import FOCUS_ORDER, Finding, Rule, finding
from app.snapshot import PageElement, Snapshot


def tabindex(element: PageElement) -> int:
    try:
        return int(element.attributes.get("tabindex", "0"))
    except ValueError:
        return 0  # browsers ignore a value that is not a number


def check(page: Snapshot) -> list[Finding]:
    return [
        finding(element, f'This element has tabindex="{tabindex(element)}".')
        for element in page.elements
        if element.exposed and tabindex(element) > 0
    ]


RULE = Rule(
    id="positive-tabindex",
    title="The keyboard order should be natural",
    severity="moderate",
    wcag=(FOCUS_ORDER,),
    best_practice=True,
    description=(
        "A tabindex above 0 moves an element to the front of the keyboard order. "
        "The focus then jumps around the page in an order that nobody expects."
    ),
    who_is_affected="People who move through the page with a keyboard instead of a mouse.",
    how_to_fix=(
        'Remove the number, or use tabindex="0". Put the elements in the right order '
        "in the HTML instead."
    ),
    example_before='<input id="name" tabindex="3">',
    example_after='<input id="name">',
    check=check,
)
