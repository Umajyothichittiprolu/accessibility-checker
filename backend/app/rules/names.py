"""Working out the accessible name: the words a screen reader announces for an element."""

from app.snapshot import PageElement


def accessible_name(element: PageElement) -> str:
    """The first source with text wins, in the order that browsers use."""
    parts = element.name
    if parts is None:
        return ""
    sources = [
        parts.labelledby,
        parts.aria_label,
        parts.label,
        element.attributes.get("alt", "") if element.tag in ("img", "input") else "",
        parts.value if is_input_button(element) else "",
        parts.content,
        element.attributes.get("title", ""),
    ]
    return next((text.strip() for text in sources if text.strip()), "")


def input_type(element: PageElement) -> str:
    return element.attributes.get("type", "text").strip().lower()


def is_input_button(element: PageElement) -> bool:
    return element.tag == "input" and input_type(element) in ("button", "submit", "reset")


def is_image(element: PageElement) -> bool:
    return (
        element.role == "img"
        or (element.tag == "img" and element.role in ("", "image"))
        or (element.tag == "input" and input_type(element) == "image")
    )


def is_button(element: PageElement) -> bool:
    return element.tag == "button" or element.role == "button" or is_input_button(element)


def is_link(element: PageElement) -> bool:
    return element.role == "link" or (
        element.tag == "a" and "href" in element.attributes and element.role == ""
    )


def is_form_field(element: PageElement) -> bool:
    if element.tag in ("select", "textarea"):
        return True
    no_label_needed = ("hidden", "image", "button", "submit", "reset")
    return element.tag == "input" and input_type(element) not in no_label_needed
