"""The shapes of the data that the API receives and sends."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.rules.base import Rule, Severity

ScanStatus = Literal["queued", "running", "done", "failed"]


class ApiModel(BaseModel):
    """Python names in snake_case, JSON names in camelCase."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class NewScan(ApiModel):
    url: str


class SeverityCounts(ApiModel):
    critical: int = 0
    serious: int = 0
    moderate: int = 0


class ScanSummary(ApiModel):
    id: str
    url: str
    final_url: str | None  # unknown until the page has been opened, like the title
    page_title: str | None
    host: str
    status: ScanStatus
    error: str | None
    created_at: datetime
    finished_at: datetime | None
    score: int | None
    counts: SeverityCounts


class ScanPage(ApiModel):
    items: list[ScanSummary]
    total: int
    page: int
    page_size: int


class ElementBox(ApiModel):
    """A place on the screenshot, in pixels."""

    x: int
    y: int
    width: int
    height: int


class ElementContrast(ApiModel):
    foreground: str
    background: str
    ratio: float
    required: float
    suggested_foreground: str


class AffectedElement(ApiModel):
    selector: str
    html: str
    message: str
    box: ElementBox | None
    contrast: ElementContrast | None


class RuleResult(ApiModel):
    """What one rule found. This is stored; the explanations are added when it is read."""

    rule_id: str
    total: int
    elements: list[AffectedElement]


class WcagCriterion(ApiModel):
    criterion: str
    name: str
    level: str
    url: str


class RuleInfo(ApiModel):
    rule_id: str
    title: str
    severity: Severity
    wcag: list[WcagCriterion]
    best_practice: bool
    description: str
    who_is_affected: str
    how_to_fix: str
    example_before: str
    example_after: str

    @classmethod
    def from_rule(cls, rule: Rule) -> "RuleInfo":
        return cls(
            rule_id=rule.id,
            title=rule.title,
            severity=rule.severity,
            wcag=[
                WcagCriterion(
                    criterion=item.criterion, name=item.name, level=item.level, url=item.url
                )
                for item in rule.wcag
            ],
            best_practice=rule.best_practice,
            description=rule.description,
            who_is_affected=rule.who_is_affected,
            how_to_fix=rule.how_to_fix,
            example_before=rule.example_before,
            example_after=rule.example_after,
        )


class Issue(RuleInfo):
    total: int
    elements: list[AffectedElement]


class PassedRule(ApiModel):
    rule_id: str
    title: str


class ScreenshotInfo(ApiModel):
    url: str
    width: int
    height: int


class PreviousScan(ApiModel):
    id: str
    score: int
    created_at: datetime
    new_count: int
    fixed_count: int


class Scan(ScanSummary):
    issues: list[Issue]
    needs_review: list[Issue]
    passed_rules: list[PassedRule]
    screenshot: ScreenshotInfo | None
    previous: PreviousScan | None


class TrendPoint(ApiModel):
    id: str
    created_at: datetime
    score: int


class ContrastPasses(ApiModel):
    aa_normal: bool
    aa_large: bool
    aaa_normal: bool
    aaa_large: bool


class ContrastResult(ApiModel):
    ratio: float
    passes: ContrastPasses
    suggested_foreground: str | None
