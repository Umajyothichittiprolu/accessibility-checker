"""Parts of the API that do not belong to one scan: the rules and the contrast tool."""

from fastapi import APIRouter, HTTPException

from app.colors import Color, contrast_ratio, parse_hex, round_ratio, suggest_foreground
from app.rules import ALL_RULES
from app.schemas import ContrastPasses, ContrastResult, RuleInfo

router = APIRouter()


@router.get("/rules", tags=["rules"], summary="Everything we check, in plain words")
async def list_rules() -> list[RuleInfo]:
    return [RuleInfo.from_rule(rule) for rule in ALL_RULES]


def read_color(text: str, name: str) -> Color:
    color = parse_hex(text)
    if color is None:
        raise HTTPException(
            422, f"The {name} colour is not valid. Use a hex colour such as #1a2b3c."
        )
    return color


@router.get("/contrast", tags=["contrast"], summary="Measure the contrast of two colours")
async def get_contrast(foreground: str, background: str) -> ContrastResult:
    front, back = read_color(foreground, "text"), read_color(background, "background")
    ratio = contrast_ratio(front, back)
    return ContrastResult(
        ratio=round_ratio(ratio),
        passes=ContrastPasses(
            aa_normal=ratio >= 4.5,
            aa_large=ratio >= 3,
            aaa_normal=ratio >= 7,
            aaa_large=ratio >= 4.5,
        ),
        suggested_foreground=None if ratio >= 4.5 else suggest_foreground(front, back, 4.5),
    )
