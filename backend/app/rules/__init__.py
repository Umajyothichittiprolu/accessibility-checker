"""All accessibility rules. Each one is a small file with its explanation and one function."""

from app.rules import (
    button_name,
    form_label,
    image_alt,
    link_name,
)

ALL_RULES = [
    image_alt.RULE,
    form_label.RULE,
    button_name.RULE,
    link_name.RULE,
]

RULES_BY_ID = {rule.id: rule for rule in ALL_RULES}
