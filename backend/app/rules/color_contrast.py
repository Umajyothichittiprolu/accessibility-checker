from app.colors import (
    TRANSPARENT,
    WHITE,
    Color,
    contrast_ratio,
    fade,
    place_over,
    round_ratio,
    suggest_foreground,
    to_hex,
)
from app.rules.base import CONTRAST, ContrastFacts, Finding, Rule, finding
from app.snapshot import PageElement, Snapshot, TextFacts

NORMAL_TEXT = 4.5
LARGE_TEXT = 3


def required_ratio(text: TextFacts) -> float:
    is_bold = text.font_weight >= 700
    is_large = text.font_size >= 24 or (is_bold and text.font_size >= 18.66)
    return LARGE_TEXT if is_large else NORMAL_TEXT


def colors_on_screen(text: TextFacts) -> tuple[Color, Color] | None:
    """The text colour and the background colour as people see them.

    We follow two points outwards from the text to the page: one on a letter and one just
    beside it. Every element on the way paints its background behind both, and then
    its opacity fades both. Returns None when a picture or gradient lies behind the text.
    """
    letter = Color(*text.color)
    beside = TRANSPARENT
    for layer in text.layers:
        if beside.alpha == 1:
            break  # solid: nothing further back can shine through
        if layer.image:
            return None
        background = Color(*layer.background)
        letter = fade(place_over(letter, background), layer.opacity)
        beside = fade(place_over(beside, background), layer.opacity)
    return place_over(letter, WHITE), place_over(beside, WHITE)


def check_text(element: PageElement, text: TextFacts) -> Finding | None:
    if text.overlaps:
        message = "Another element lies behind this text, so please check the contrast yourself."
        return finding(element, message, needs_review=True)
    colors = colors_on_screen(text)
    if colors is None:
        message = "This text is on an image or gradient, so please check the contrast yourself."
        return finding(element, message, needs_review=True)

    foreground, background = colors
    if text.color[3] == 0 and not text.effects:
        return None  # fully transparent text is not meant to be seen
    if to_hex(foreground) == to_hex(background) and not text.effects:
        message = "This text has the colour of its background. Please check if that is on purpose."
        return finding(element, message, needs_review=True)
    required = required_ratio(text)
    ratio = contrast_ratio(foreground, background)
    if ratio >= required:
        return None
    if text.effects:
        message = "This text has a visual effect, so please check the contrast yourself."
        return finding(element, message, needs_review=True)

    message = f"The contrast is {round_ratio(ratio)}:1, but {required}:1 is needed."
    if text.color[3] < 1 or any(layer.opacity < 1 for layer in text.layers):
        message += " The text is partly transparent: make it solid when you use the new colour."
    contrast = ContrastFacts(
        foreground=to_hex(foreground),
        background=to_hex(background),
        ratio=round_ratio(ratio),
        required=required,
        suggested_foreground=suggest_foreground(foreground, background, required),
    )
    return finding(element, message, contrast=contrast)


def check(page: Snapshot) -> list[Finding]:
    return [
        found
        for element in page.elements
        if element.exposed and element.on_screen and element.text and not element.text.inactive
        if (found := check_text(element, element.text))
    ]


RULE = Rule(
    id="color-contrast",
    title="Text needs enough contrast",
    severity="serious",
    wcag=(CONTRAST,),
    description=(
        "The colour of the text is too close to the colour behind it. Normal text needs "
        "a contrast of at least 4.5:1, and large text at least 3:1."
    ),
    who_is_affected=(
        "People with low vision or colour blindness, older people, "
        "and anyone who reads a screen in bright sunlight."
    ),
    how_to_fix=(
        "Make the text darker or the background lighter, or the other way round. "
        "The suggested colour keeps the same hue and has just enough contrast."
    ),
    example_before="color: #999999; background: #ffffff; /* 2.84:1 */",
    example_after="color: #767676; background: #ffffff; /* 4.54:1 */",
    check=check,
)
