from app.rules.base import INFO_AND_RELATIONSHIPS, Finding, Rule, page_finding
from app.snapshot import Snapshot


def check(page: Snapshot) -> list[Finding]:
    has_main = any(
        element.exposed and (element.role == "main" or (element.tag == "main" and not element.role))
        for element in page.elements
    )
    return [] if has_main else [page_finding(page, "The page does not mark its main content.")]


RULE = Rule(
    id="landmark-main",
    title="Main content should be marked",
    severity="moderate",
    wcag=(INFO_AND_RELATIONSHIPS,),
    best_practice=True,
    description=(
        "The page has no main element. It tells assistive technology where the real content "
        "starts, after the logo and the menus."
    ),
    who_is_affected=(
        "People who use a screen reader or a keyboard, who want to skip the parts "
        "that repeat on every page."
    ),
    how_to_fix="Put the main content of the page inside one main element.",
    example_before='<div class="content">…</div>',
    example_after="<main>…</main>",
    check=check,
)
