from app.rules.base import NAME_ROLE_VALUE, Finding, Rule, finding
from app.rules.names import accessible_name, input_type, is_button
from app.snapshot import PageElement, Snapshot


def has_built_in_name(element: PageElement) -> bool:
    """Browsers name <input type="submit"> and type="reset" themselves when value is missing."""
    return element.tag == "input" and input_type(element) in ("submit", "reset")


def check(page: Snapshot) -> list[Finding]:
    return [
        finding(element, "This button has no name that can be read aloud.")
        for element in page.elements
        if is_button(element)
        and element.exposed
        and not accessible_name(element)
        and not has_built_in_name(element)
    ]


RULE = Rule(
    id="button-name",
    title="Buttons need a name",
    severity="critical",
    wcag=(NAME_ROLE_VALUE,),
    description=(
        "A button has no text. This often happens with buttons that show only an icon. "
        "A screen reader then says just “button”."
    ),
    who_is_affected=(
        "People who use a screen reader cannot tell what the button does, "
        "and people who use voice control cannot say its name to press it."
    ),
    how_to_fix=(
        "Put text inside the button. If only an icon should be visible, "
        "add an aria-label that says what the button does."
    ),
    example_before="<button><svg>…</svg></button>",
    example_after='<button aria-label="Close"><svg aria-hidden="true">…</svg></button>',
    check=check,
)
