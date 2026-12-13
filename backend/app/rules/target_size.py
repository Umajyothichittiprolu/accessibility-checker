from math import hypot

from app.rules.base import TARGET_SIZE, Finding, Rule, finding
from app.snapshot import Box, PageElement, Snapshot

MINIMUM = 24
# Browsers work with fractions of a pixel, so 23.9 is not a real difference.
TOLERANCE = 0.5


def is_large_enough(box: Box) -> bool:
    return min(box.width, box.height) >= MINIMUM - TOLERANCE


def center(box: Box) -> tuple[float, float]:
    return box.x + box.width / 2, box.y + box.height / 2


def is_too_close(small: Box, other: Box) -> bool:
    """The spacing exception: would a 24 px circle on the small target touch the other one?"""
    x, y = center(small)
    if is_large_enough(other):
        # Distance from the circle's centre to the nearest point of the other target.
        nearest_x = min(max(x, other.x), other.x + other.width)
        nearest_y = min(max(y, other.y), other.y + other.height)
        return hypot(x - nearest_x, y - nearest_y) < MINIMUM / 2 - TOLERANCE
    other_x, other_y = center(other)
    return hypot(x - other_x, y - other_y) < MINIMUM - TOLERANCE


def check(page: Snapshot) -> list[Finding]:
    targets: list[PageElement] = [
        element
        for element in page.elements
        if element.target and element.on_screen and not element.target.inactive
    ]
    findings = []
    for element in targets:
        target = element.target
        is_exempt = target.in_sentence or target.browser_look or not element.exposed
        if is_large_enough(target.box) or is_exempt:
            continue
        has_close_neighbour = any(
            other is not element
            # A bar that stays in place while the page scrolls is only above it for a moment.
            and other.target.fixed == target.fixed
            and is_too_close(target.box, other.target.box)
            for other in targets
        )
        if has_close_neighbour:
            width, height = round(target.box.width), round(target.box.height)
            message = f"This target is {width} by {height} pixels and very close to another one."
            findings.append(finding(element, message))
    return findings


RULE = Rule(
    id="target-size",
    title="Buttons and links must be easy to hit",
    severity="moderate",
    wcag=(TARGET_SIZE,),
    description=(
        "Something to click or tap is smaller than 24 by 24 pixels and has too little space "
        "around it. Links inside a sentence are allowed to be smaller."
    ),
    who_is_affected=(
        "People whose hands shake or who cannot point precisely, "
        "and everyone who uses a phone with one hand."
    ),
    how_to_fix=(
        "Make the target at least 24 by 24 pixels, for example with padding, "
        "or leave more space between small targets."
    ),
    example_before=".icon-button { width: 16px; height: 16px; }",
    example_after=".icon-button { width: 24px; height: 24px; }",
    check=check,
)
