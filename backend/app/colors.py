"""Colour maths: mixing transparent colours and measuring contrast.

The formulas come from WCAG 2.2: https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio
"""

import colorsys
import math
import re
from functools import lru_cache
from typing import NamedTuple


class Color(NamedTuple):
    """Red, green and blue from 0 to 255, and alpha from 0 (invisible) to 1 (solid)."""

    red: float
    green: float
    blue: float
    alpha: float = 1


WHITE = Color(255, 255, 255)
TRANSPARENT = Color(0, 0, 0, 0)

HEX_COLOR = re.compile(r"#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})")


def parse_hex(text: str) -> Color | None:
    """Read #rgb or #rrggbb. Returns None when the text is not a colour."""
    match = HEX_COLOR.fullmatch(text.strip())
    if not match:
        return None
    digits = match[1]
    if len(digits) == 3:
        digits = "".join(digit * 2 for digit in digits)
    return Color(int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


def to_hex(color: Color) -> str:
    return f"#{round(color.red):02x}{round(color.green):02x}{round(color.blue):02x}"


def place_over(top: Color, bottom: Color) -> Color:
    """The colour you see when `top` lies on `bottom`."""
    alpha = top.alpha + bottom.alpha * (1 - top.alpha)
    if alpha == 0:
        return TRANSPARENT

    def mix(top_part: float, bottom_part: float) -> float:
        return (top_part * top.alpha + bottom_part * bottom.alpha * (1 - top.alpha)) / alpha

    return Color(
        mix(top.red, bottom.red),
        mix(top.green, bottom.green),
        mix(top.blue, bottom.blue),
        alpha,
    )


def fade(color: Color, opacity: float) -> Color:
    return color._replace(alpha=color.alpha * opacity)


def luminance(color: Color) -> float:
    """How bright a solid colour looks to people, from 0 (black) to 1 (white)."""

    def linear(part: float) -> float:
        value = part / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return 0.2126 * linear(color.red) + 0.7152 * linear(color.green) + 0.0722 * linear(color.blue)


def contrast_ratio(first: Color, second: Color) -> float:
    """From 1 (same colour) to 21 (black and white)."""
    lighter, darker = sorted((luminance(first), luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def round_ratio(ratio: float) -> float:
    """Round down, so that 4.499 never looks like a passing 4.5."""
    return math.floor(ratio * 100) / 100


@lru_cache(maxsize=1000)
def suggest_foreground(foreground: Color, background: Color, required: float) -> str | None:
    """The nearest lighter or darker shade of the same hue that has enough contrast.

    Returns None when neither direction can reach the required ratio.
    """
    hue, lightness, saturation = colorsys.rgb_to_hls(*(part / 255 for part in foreground[:3]))

    def shade(new_lightness: float) -> Color:
        parts = colorsys.hls_to_rgb(hue, new_lightness, saturation)
        # Round the colour before it is measured, because that is the one people will use.
        return parse_hex(to_hex(Color(*(part * 255 for part in parts))))

    def passes(new_lightness: float) -> bool:
        return contrast_ratio(shade(new_lightness), background) >= required

    if passes(lightness):
        return to_hex(shade(lightness))

    found = []
    for end in (0, 1):  # towards black and towards white
        if not passes(end):
            continue
        # Halve the distance between a shade that fails and one that passes, again and again.
        failing, passing = lightness, end
        for _ in range(12):
            middle = (failing + passing) / 2
            if passes(middle):
                passing = middle
            else:
                failing = middle
        found.append(passing)
    if not found:
        return None
    return to_hex(shade(min(found, key=lambda candidate: abs(candidate - lightness))))
