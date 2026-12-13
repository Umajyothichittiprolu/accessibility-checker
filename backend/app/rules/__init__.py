"""All accessibility rules. Each one is a small file with its explanation and one function."""

from app.rules import (
    image_alt,
)

ALL_RULES = [
    image_alt.RULE,
]

RULES_BY_ID = {rule.id: rule for rule in ALL_RULES}
