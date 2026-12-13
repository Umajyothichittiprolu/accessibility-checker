"""Turns the facts about a page into a report: issues, counts and a score."""

from dataclasses import asdict, dataclass
from math import log2

from app.rules import ALL_RULES, RULES_BY_ID
from app.rules.base import Finding
from app.scanner import ScannedPage, Screenshot
from app.schemas import (
    AffectedElement,
    ElementBox,
    ElementContrast,
    RuleResult,
    SeverityCounts,
)

MAX_ELEMENTS_PER_RULE = 50

PENALTIES = {"critical": 10, "serious": 6, "moderate": 3}


@dataclass(frozen=True)
class Report:
    issues: list[RuleResult]
    needs_review: list[RuleResult]
    passed_rules: list[str]
    counts: SeverityCounts
    score: int


def build_report(page: ScannedPage) -> Report:
    issues, needs_review, passed_rules = [], [], []
    for rule in ALL_RULES:
        findings = rule.check(page.snapshot)
        certain = [found for found in findings if not found.needs_review]
        uncertain = [found for found in findings if found.needs_review]
        if certain:
            issues.append(summarize(rule.id, certain, page.screenshot))
        if uncertain:
            needs_review.append(summarize(rule.id, uncertain, page.screenshot))
        if not findings:
            passed_rules.append(rule.id)
    return Report(
        issues, needs_review, passed_rules, count_by_severity(issues), calculate_score(issues)
    )


def calculate_score(issues: list[RuleResult]) -> int:
    """100 minus a penalty for every kind of problem.

    penalty = weight × log2(1 + number of elements), so each doubling adds one more weight:
    1 element costs 1 × the weight, 3 cost 2 ×, 7 cost 3 ×, 15 cost 4 ×.
    The weights are 10 for critical, 6 for serious and 3 for moderate problems.
    """
    penalty = sum(
        PENALTIES[RULES_BY_ID[issue.rule_id].severity] * log2(1 + issue.total) for issue in issues
    )
    return max(0, round(100 - penalty))


def count_by_severity(issues: list[RuleResult]) -> SeverityCounts:
    counts = {"critical": 0, "serious": 0, "moderate": 0}
    for issue in issues:
        counts[RULES_BY_ID[issue.rule_id].severity] += issue.total
    return SeverityCounts(**counts)


def summarize(rule_id: str, findings: list[Finding], screenshot: Screenshot | None) -> RuleResult:
    return RuleResult(
        rule_id=rule_id,
        total=len(findings),
        elements=[
            AffectedElement(
                selector=found.selector[:1000],
                html=found.html[:300],
                message=found.message,
                box=box_on_screenshot(found, screenshot),
                contrast=ElementContrast(**asdict(found.contrast)) if found.contrast else None,
            )
            for found in findings[:MAX_ELEMENTS_PER_RULE]
        ],
    )


def box_on_screenshot(found: Finding, screenshot: Screenshot | None) -> ElementBox | None:
    """Where to draw the marker, or None when the element is not in the picture."""
    if screenshot is None or found.element is None or not found.element.on_screen:
        return None
    box = found.element.box
    left, top = max(0, round(box.x)), max(0, round(box.y))
    right = min(screenshot.width, round(box.x + box.width))
    bottom = min(screenshot.height, round(box.y + box.height))
    if right <= left or bottom <= top:
        return None
    return ElementBox(x=left, y=top, width=right - left, height=bottom - top)
