from collections import defaultdict
from collections.abc import Callable, Iterator
from math import hypot

from app.rules.base import TARGET_SIZE, Finding, Rule, finding
from app.snapshot import Box, PageElement, Snapshot

MINIMUM = 24
# Browsers work with fractions of a pixel, so 23.9 is not a real difference.
TOLERANCE = 0.5
# The page is divided into squares of this size, see find_neighbours.
SQUARE = 100


def is_large_enough(box: Box) -> bool:
    return min(box.width, box.height) >= MINIMUM - TOLERANCE


def center(box: Box) -> tuple[float, float]:
    return box.x + box.width / 2, box.y + box.height / 2


def is_too_close(small: Box, other: Box) -> bool:
    """The spacing exception of WCAG: put a circle of 24 px on the middle of the small target.

    It must not touch the other target, or the circle of the other one if that is small too.
    """
    x, y = center(small)
    # Distance from the middle of the circle to the nearest point of the other target.
    nearest_x = min(max(x, other.x), other.x + other.width)
    nearest_y = min(max(y, other.y), other.y + other.height)
    if hypot(x - nearest_x, y - nearest_y) < MINIMUM / 2 - TOLERANCE:
        return True
    if is_large_enough(other):
        return False
    other_x, other_y = center(other)
    return hypot(x - other_x, y - other_y) < MINIMUM - TOLERANCE


def squares_of(box: Box, margin: int = 0) -> Iterator[tuple[int, int]]:
    """The squares of the page that a box lies in, or comes close to."""
    for column in range(
        int((box.x - margin) // SQUARE), int((box.x + box.width + margin) // SQUARE) + 1
    ):
        for row in range(
            int((box.y - margin) // SQUARE), int((box.y + box.height + margin) // SQUARE) + 1
        ):
            yield column, row


def find_neighbours(targets: list[PageElement]) -> Callable[[PageElement], list[PageElement]]:
    """A function that gives the targets near another one.

    Comparing every target with every other takes minutes on a page with thousands of links.
    """
    by_square = defaultdict(list)
    very_large = []  # they would fill too many squares, so they count as near to everything
    for target in targets:
        box = target.target.box
        if max(box.width, box.height) > 20 * SQUARE:
            very_large.append(target)
            continue
        for square in squares_of(box):
            by_square[square].append(target)

    def near(element: PageElement) -> list[PageElement]:
        squares = squares_of(element.target.box, margin=MINIMUM)
        return very_large + [other for square in squares for other in by_square.get(square, [])]

    return near


def check(page: Snapshot) -> list[Finding]:
    targets: list[PageElement] = [
        element
        for element in page.elements
        if element.target and element.on_screen and not element.target.inactive
    ]
    neighbours_of = find_neighbours(targets)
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
            for other in neighbours_of(element)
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
