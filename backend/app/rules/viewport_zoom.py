import re

from app.rules.base import RESIZE_TEXT, Finding, Rule
from app.snapshot import Snapshot

# WCAG asks that text can be enlarged to 200%.
REQUIRED_ZOOM = 2


def blocks_zoom(content: str) -> bool:
    settings = {}
    for part in re.split(r"[,;]", content.lower()):
        key, _, value = part.partition("=")
        settings[key.strip()] = value.strip()

    if settings.get("user-scalable") in ("no", "0"):
        return True
    try:
        maximum = float(settings["maximum-scale"])
    except (KeyError, ValueError):
        return False
    return 0 <= maximum < REQUIRED_ZOOM


def check(page: Snapshot) -> list[Finding]:
    return [
        Finding("This setting stops people from zooming in.", viewport.selector, viewport.html)
        for viewport in page.viewports
        if blocks_zoom(viewport.content)
    ]


RULE = Rule(
    id="viewport-zoom",
    title="Zooming must be possible",
    severity="serious",
    wcag=(RESIZE_TEXT,),
    description=(
        "The viewport tag tells phones not to let people zoom in, or to stop before the text "
        "is twice as large."
    ),
    who_is_affected=(
        "People with low vision who enlarge the page to read it, "
        "and anyone who reads small text on a phone."
    ),
    how_to_fix="Remove user-scalable=no and maximum-scale from the viewport tag.",
    example_before=(
        '<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">'
    ),
    example_after='<meta name="viewport" content="width=device-width, initial-scale=1">',
    check=check,
)
