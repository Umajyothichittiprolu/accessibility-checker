from app.rules.base import LINK_PURPOSE, NAME_ROLE_VALUE, Finding, Rule, finding
from app.rules.names import accessible_name, is_link
from app.snapshot import Snapshot


def check(page: Snapshot) -> list[Finding]:
    return [
        finding(element, "This link has no text that can be read aloud.")
        for element in page.elements
        if is_link(element) and element.exposed and not accessible_name(element)
    ]


RULE = Rule(
    id="link-name",
    title="Links need text",
    severity="serious",
    wcag=(LINK_PURPOSE, NAME_ROLE_VALUE),
    description=(
        "A link has no text, for example because it contains only an icon or an image "
        "without a text alternative. A screen reader may then read out the web address."
    ),
    who_is_affected=(
        "People who use a screen reader, who often jump from link to link "
        "and need to know where each one goes."
    ),
    how_to_fix=(
        "Write text inside the link that says where it goes. For a linked image, "
        "describe the destination in the image's alt attribute."
    ),
    example_before='<a href="/cart"><img src="cart.svg" alt=""></a>',
    example_after='<a href="/cart"><img src="cart.svg" alt="Shopping cart"></a>',
    check=check,
)
