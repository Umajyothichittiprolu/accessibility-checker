"""All accessibility rules. Each one is a small file with its explanation and one function."""

from app.rules import (
    button_name,
    color_contrast,
    form_label,
    heading_order,
    html_lang,
    image_alt,
    landmark_main,
    link_name,
    page_title,
    viewport_zoom,
)

ALL_RULES = [
    image_alt.RULE,
    form_label.RULE,
    button_name.RULE,
    color_contrast.RULE,
    link_name.RULE,
    html_lang.RULE,
    page_title.RULE,
    viewport_zoom.RULE,
    heading_order.RULE,
    landmark_main.RULE,
]

RULES_BY_ID = {rule.id: rule for rule in ALL_RULES}
