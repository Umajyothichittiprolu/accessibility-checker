from app.rules.base import PAGE_TITLED, Finding, Rule, page_finding
from app.snapshot import Snapshot


def check(page: Snapshot) -> list[Finding]:
    if page.title.strip():
        return []
    return [page_finding(page, "The page has no title.")]


RULE = Rule(
    id="page-title",
    title="The page needs a title",
    severity="serious",
    wcag=(PAGE_TITLED,),
    description=(
        "The title element is missing or empty. The title is the first thing a screen reader "
        "says, and the text people see on the browser tab."
    ),
    who_is_affected=(
        "People who use a screen reader, and everyone who has several tabs open "
        "or looks for the page in their history."
    ),
    how_to_fix="Add a short title that names this page first, and then the website.",
    example_before="<title></title>",
    example_after="<title>Opening hours – City Library</title>",
    check=check,
)
