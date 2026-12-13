from app.rules.base import INFO_AND_RELATIONSHIPS, Finding, Rule, finding, page_finding
from app.rules.names import accessible_name
from app.snapshot import PageElement, Snapshot

HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")


def heading_level(element: PageElement) -> int | None:
    """1 to 6 for headings, None for everything else."""
    is_tag = element.tag in HEADING_TAGS and element.role in ("", "heading")
    if not is_tag and element.role != "heading":
        return None
    stated_level = element.attributes.get("aria-level", "")
    if stated_level.isascii() and stated_level.isdigit() and int(stated_level) > 0:
        return int(stated_level)
    # A heading made with role="heading" and no level counts as level 2.
    return int(element.tag[1]) if is_tag else 2


def check(page: Snapshot) -> list[Finding]:
    headings = [
        (element, level)
        for element in page.elements
        if element.exposed and (level := heading_level(element))
    ]
    findings = []
    if not any(level == 1 for _, level in headings):
        findings.append(page_finding(page, "The page has no main heading (h1)."))

    previous_level = None
    for element, level in headings:
        if not accessible_name(element):
            findings.append(finding(element, "This heading is empty."))
            continue
        if previous_level and level > previous_level + 1:
            message = f"This heading jumps from level {previous_level} to level {level}."
            findings.append(finding(element, message))
        previous_level = level
    return findings


RULE = Rule(
    id="heading-order",
    title="Headings should form an outline",
    severity="moderate",
    wcag=(INFO_AND_RELATIONSHIPS,),
    best_practice=True,
    description=(
        "Headings are the table of contents of a page. This page has no main heading, "
        "has an empty heading, or skips a level, so the outline has gaps."
    ),
    who_is_affected=(
        "People who use a screen reader, who often jump from heading to heading "
        "to find the part they need."
    ),
    how_to_fix=(
        "Use one h1 for the subject of the page, h2 for its sections and h3 inside those. "
        "Choose the level by its place in the outline, and set the text size with CSS."
    ),
    example_before="<h1>Recipes</h1>\n<h4>Soups</h4>",
    example_after="<h1>Recipes</h1>\n<h2>Soups</h2>",
    check=check,
)
