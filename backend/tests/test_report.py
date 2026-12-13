import pytest

from app.report import build_report, calculate_score, compare
from app.scanner import ScannedPage, Screenshot
from app.schemas import AffectedElement, RuleResult

SCREENSHOT = Screenshot(b"", 1280, 1000)


def result(rule_id, total, selectors=()):
    elements = [
        AffectedElement(selector=selector, html="", message="", box=None, contrast=None)
        for selector in selectors
    ]
    return RuleResult(rule_id=rule_id, total=total, elements=elements)


@pytest.mark.parametrize(
    ("totals", "score"),
    [
        ({}, 100),
        ({"image-alt": 1}, 90),
        ({"image-alt": 3}, 80),
        ({"image-alt": 7}, 70),
        ({"color-contrast": 1}, 94),
        ({"landmark-main": 1}, 97),
        ({"image-alt": 1, "color-contrast": 3, "landmark-main": 1}, 75),
        ({"image-alt": 500, "form-label": 500, "button-name": 500}, 0),
    ],
)
def test_score(totals, score):
    assert calculate_score([result(rule_id, total) for rule_id, total in totals.items()]) == score


def test_only_fifty_elements_are_kept_with_the_true_total(snapshot):
    page = snapshot("<button></button>" * 70)
    report = build_report(ScannedPage("", page, SCREENSHOT))
    buttons = next(issue for issue in report.issues if issue.rule_id == "button-name")
    assert buttons.total == 70
    assert len(buttons.elements) == 50
    assert report.counts.critical == 70


def test_uncertain_findings_do_not_lower_the_score(snapshot):
    body = '<main><h1>A</h1><p style="background: linear-gradient(red, blue)">Text</p></main>'
    report = build_report(ScannedPage("", snapshot(body), SCREENSHOT))
    assert report.score == 100
    assert report.issues == []
    assert [review.rule_id for review in report.needs_review] == ["color-contrast"]
    assert "color-contrast" not in report.passed_rules
    assert len(report.passed_rules) == 12


def test_boxes_fit_the_screenshot(snapshot):
    page = snapshot("""
        <p style="color: #ccc; margin: 0 -20px">Wide</p>
        <p style="color: #ccc; position: absolute; margin: 0; top: 990px">On the edge</p>
        <p style="color: #ccc; position: absolute; top: 2000px">Below the picture</p>
        <input style="position: absolute; left: -999px">
    """)
    report = build_report(ScannedPage("", page, SCREENSHOT))
    contrast = next(issue for issue in report.issues if issue.rule_id == "color-contrast")
    wide, edge, below = [element.box for element in contrast.elements]
    assert (wide.x, wide.width) == (0, 1280)
    assert edge.y + edge.height == 1000
    assert below is None
    field = next(issue for issue in report.issues if issue.rule_id == "form-label")
    assert field.elements[0].box is None


def test_comparison_by_rule_and_selector():
    before = [result("image-alt", 2, ["#a", "#b"]), result("link-name", 1, ["#c"])]
    now = [result("image-alt", 2, ["#b", "#d"]), result("form-label", 1, ["#c"])]
    assert compare(now, before) == (2, 2)  # new: #d and the field; fixed: #a and the link
    assert compare(before, before) == (0, 0)


def test_comparison_uses_totals_when_not_all_elements_are_stored():
    many = [str(number) for number in range(50)]
    before = [result("color-contrast", 80, many)]
    now = [result("color-contrast", 60, many)]
    assert compare(now, before) == (0, 20)
    assert compare(before, now) == (20, 0)
    assert compare([], before) == (0, 80)
