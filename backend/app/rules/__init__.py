"""All accessibility rules. Each one is a small file with its explanation and one function."""

from app.rules import (
    button_name,
    form_label,
    html_lang,
    image_alt,
    link_name,
    page_title,
    viewport_zoom,
)

ALL_RULES = [
    image_alt.RULE,
    form_label.RULE,
    button_name.RULE,
    link_name.RULE,
    html_lang.RULE,
    page_title.RULE,
    viewport_zoom.RULE,
]

RULES_BY_ID = {rule.id: rule for rule in ALL_RULES}
