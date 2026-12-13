from app.rules.base import INFO_AND_RELATIONSHIPS, NAME_ROLE_VALUE, Finding, Rule, finding
from app.rules.names import accessible_name, is_form_field
from app.snapshot import Snapshot


def check(page: Snapshot) -> list[Finding]:
    findings = []
    for element in page.elements:
        if not is_form_field(element) or not element.exposed or accessible_name(element):
            continue
        message = "This field has no label."
        if element.attributes.get("placeholder"):
            message = "This field has only a placeholder, which disappears when people type."
        findings.append(finding(element, message))
    return findings


RULE = Rule(
    id="form-label",
    title="Form fields need a label",
    severity="critical",
    wcag=(INFO_AND_RELATIONSHIPS, NAME_ROLE_VALUE),
    description=(
        "A form field has no label that is connected to it in the code. "
        "A placeholder does not count: it disappears as soon as people type."
    ),
    who_is_affected=(
        "People who use a screen reader cannot know what to fill in. People who use voice "
        "control cannot name the field, and people with memory problems lose track of it."
    ),
    how_to_fix=(
        "Add a label element and connect it: give the field an id, "
        "and use the same value in the label's for attribute."
    ),
    example_before='<input type="email" placeholder="Email">',
    example_after='<label for="email">Email</label>\n<input type="email" id="email">',
    check=check,
)
