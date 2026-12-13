import pytest

from app.colors import (
    WHITE,
    Color,
    contrast_ratio,
    fade,
    parse_hex,
    place_over,
    round_ratio,
    suggest_foreground,
    to_hex,
)

BLACK = Color(0, 0, 0)


@pytest.mark.parametrize(
    ("foreground", "background", "expected"),
    [
        ("#000000", "#ffffff", 21.0),
        ("#ffffff", "#ffffff", 1.0),
        ("#777777", "#ffffff", 4.47),  # the well-known grey that only just fails
        ("#767676", "#ffffff", 4.54),  # and the one that only just passes
        ("#ff0000", "#ffffff", 3.99),
        ("#0000ff", "#ffffff", 8.59),
    ],
)
def test_known_contrast_ratios(foreground, background, expected):
    ratio = contrast_ratio(parse_hex(foreground), parse_hex(background))
    assert round_ratio(ratio) == expected


def test_order_of_the_two_colors_does_not_matter():
    red, navy = parse_hex("#d22"), parse_hex("#001f3f")
    assert contrast_ratio(red, navy) == contrast_ratio(navy, red)


def test_ratio_is_never_rounded_up_to_a_pass():
    assert round_ratio(4.4999) == 4.49


@pytest.mark.parametrize("text", ["#abc", "abc", " #AABBCC ", "aabbcc"])
def test_reads_short_and_long_hex_colors(text):
    assert to_hex(parse_hex(text)) == "#aabbcc"


@pytest.mark.parametrize("text", ["", "#", "red", "#12", "#12345", "#1234567", "#ggg"])
def test_refuses_text_that_is_not_a_color(text):
    assert parse_hex(text) is None


def test_half_transparent_black_on_white_is_middle_grey():
    assert place_over(fade(BLACK, 0.5), WHITE) == Color(127.5, 127.5, 127.5, 1)


def test_several_transparent_layers():
    # 50% red on white is (255, 127.5, 127.5); 50% black on that halves every part.
    pink = place_over(Color(255, 0, 0, 0.5), WHITE)
    assert place_over(Color(0, 0, 0, 0.5), pink) == Color(127.5, 63.75, 63.75, 1)


def test_two_transparent_layers_stay_transparent():
    mixed = place_over(Color(0, 0, 0, 0.5), Color(255, 255, 255, 0.5))
    assert mixed.alpha == 0.75


def test_suggestion_keeps_the_hue_and_stays_close():
    # A light blue on white has to become darker, but must stay blue.
    suggestion = parse_hex(suggest_foreground(parse_hex("#66aaff"), WHITE, 4.5))
    assert suggestion.blue > suggestion.green > suggestion.red
    assert 4.5 <= contrast_ratio(suggestion, WHITE) < 4.7


def test_suggestion_gets_lighter_on_a_dark_background():
    navy = parse_hex("#001f3f")
    suggestion = parse_hex(suggest_foreground(parse_hex("#3a5f85"), navy, 4.5))
    assert contrast_ratio(suggestion, navy) >= 4.5


def test_every_suggestion_really_passes():
    samples = [Color(r, g, b) for r in (0, 90, 255) for g in (0, 130, 255) for b in (0, 120, 255)]
    for foreground in samples:
        for background in samples:
            for required in (3, 4.5):
                suggestion = suggest_foreground(foreground, background, required)
                assert contrast_ratio(parse_hex(suggestion), background) >= required


def test_no_suggestion_when_the_goal_is_impossible():
    # Nothing can reach 7:1 on a middle grey.
    assert suggest_foreground(BLACK, parse_hex("#777"), 7) is None
