from app.rules.base import NON_TEXT_CONTENT, Finding, Rule, finding
from app.rules.names import accessible_name, is_image
from app.snapshot import PageElement, Snapshot


def is_decorative(element: PageElement) -> bool:
    """An empty alt is the correct way to say: skip this picture."""
    return element.tag == "img" and element.role == "" and "alt" in element.attributes


def is_tracking_pixel(element: PageElement) -> bool:
    return element.tag == "img" and element.box.width <= 1 and element.box.height <= 1


def check(page: Snapshot) -> list[Finding]:
    return [
        finding(element, "This image has no text alternative.")
        for element in page.elements
        if is_image(element)
        and element.exposed
        and not element.inside_control
        and not accessible_name(element)
        and not is_decorative(element)
        and not is_tracking_pixel(element)
    ]


RULE = Rule(
    id="image-alt",
    title="Images need a text alternative",
    severity="critical",
    wcag=(NON_TEXT_CONTENT,),
    description=(
        "An image has no words that can stand in for it. "
        "Software that reads the page aloud can only say “image”, or read out a file name."
    ),
    who_is_affected=(
        "People who are blind or have low vision and use a screen reader, "
        "and everyone whose images do not load."
    ),
    how_to_fix=(
        "Add an alt attribute that says what the image tells the reader. "
        'If the image is only decoration, use an empty one: alt="".'
    ),
    example_before='<img src="team.jpg">',
    example_after='<img src="team.jpg" alt="Our team of five in front of the new office">',
    check=check,
)
