"""The contrast rule, on pages that the real browser has drawn."""

import pytest

from app.colors import contrast_ratio, parse_hex
from app.rules import color_contrast


def issues(page):
    return [found for found in color_contrast.check(page) if not found.needs_review]


def reviews(page):
    return [found for found in color_contrast.check(page) if found.needs_review]


def test_low_contrast_is_reported_with_a_color_that_passes(snapshot):
    (found,) = issues(snapshot('<p style="color: #999">Text</p>'))
    assert found.contrast.foreground == "#999999"
    assert found.contrast.background == "#ffffff"
    assert found.contrast.ratio == 2.84
    assert found.contrast.required == 4.5
    suggestion = parse_hex(found.contrast.suggested_foreground)
    assert contrast_ratio(suggestion, parse_hex("#fff")) >= 4.5


@pytest.mark.parametrize(
    ("style", "problems"),
    [
        ("color: #777", 1),  # 4.47:1
        ("color: #767676", 0),  # 4.54:1
        ("color: #949494; font-size: 24px", 0),  # 3.03:1 is enough for large text
        ("color: #949494; font-size: 23px", 1),
        ("color: #949494; font-size: 14pt; font-weight: bold", 0),  # 18.66px
        ("color: #949494; font-size: 18px; font-weight: bold", 1),
        ("color: #aaa; font-size: 40px", 1),
    ],
)
def test_limits_for_normal_and_large_text(snapshot, style, problems):
    assert len(issues(snapshot(f'<p style="{style}">Text</p>'))) == problems


def test_background_comes_from_the_nearest_solid_parent(snapshot):
    page = snapshot('<div style="background: #000"><p><b style="color: #333">Text</b></p></div>')
    (found,) = issues(page)
    assert found.contrast.background == "#000000"


def test_transparent_background_is_mixed(snapshot):
    # White at 50% over black is #808080.
    page = snapshot("""
        <div style="background: #000"><div style="background: rgba(255, 255, 255, .5)">
          <p style="color: #fff">Text</p>
        </div></div>
    """)
    (found,) = issues(page)
    assert found.contrast.background == "#808080"


def test_transparent_text_is_mixed_with_its_background(snapshot):
    (found,) = issues(snapshot('<p style="color: rgba(0, 0, 0, .4)">Text</p>'))
    assert found.contrast.foreground == "#999999"
    assert "make it solid" in found.message


def test_opacity_fades_the_text_and_its_background_together(snapshot):
    # Black on white inside a box at 40% on a white page: grey on white.
    page = snapshot('<div style="opacity: .4; background: #fff; color: #000">Text</div>')
    (found,) = issues(page)
    assert found.contrast.foreground == "#999999"
    assert found.contrast.background == "#ffffff"


@pytest.mark.parametrize(
    "html",
    [
        '<p hidden style="color: #eee">Hidden</p>',
        '<p style="color: #eee; visibility: hidden">Hidden</p>',
        '<p style="color: #eee; opacity: 0">Hidden</p>',
        '<p style="color: #eee; position: absolute; left: -999px">Off screen</p>',
        '<p style="color: #eee; position: absolute; width: 1px; height: 1px; '
        'overflow: hidden; clip: rect(0 0 0 0)">For screen readers</p>',
        '<p style="color: #eee; text-indent: -9999px; overflow: hidden">Replaced by a logo</p>',
        '<button disabled style="color: #ccc">Not active</button>',
        '<div aria-disabled="true" style="color: #ccc">Not active</div>',
        '<label style="color: #ccc"><input type="checkbox" disabled> Not active</label>',
        '<p style="color: #ccc">•</p>',
        '<p style="color: #ccc" aria-hidden="true">Decoration</p>',
    ],
)
def test_text_that_is_exempt_or_not_visible(snapshot, html):
    page = snapshot(html)
    assert issues(page) == reviews(page) == []


@pytest.mark.parametrize(
    "html",
    [
        '<div style="background: linear-gradient(red, blue)"><p>On a gradient</p></div>',
        '<div style="background: #fff url(x.png)"><p>On a picture</p></div>',
        '<div style="position: relative"><img alt="" src="x.png" width="400" height="200">'
        '<p style="position: absolute; top: 20px; left: 20px">Over an image</p></div>',
        "<style>.hero { position: relative } .hero::before { content: ''; position: absolute;"
        "inset: 0; background: rgba(0, 0, 0, .5); z-index: -1 }</style>"
        '<div class="hero"><p>Over a dark layer</p></div>',
        '<div style="position: fixed; top: 0; left: 0">Over a block</div>'
        '<div style="height: 100px; background: #123; margin: -8px"></div>',
        '<p style="background: linear-gradient(red, blue); background-clip: text; '
        'color: transparent">Gradient text</p>',
        '<p style="color: #eee; text-shadow: 0 0 4px #000">With a shadow</p>',
        '<p style="color: #fff">Perhaps hidden on purpose</p>',
    ],
)
def test_undecidable_text_needs_a_person(snapshot, html):
    page = snapshot(html)
    assert issues(page) == []
    assert len(reviews(page)) == 1


def test_picture_behind_a_solid_box_does_not_matter(snapshot):
    page = snapshot("""
        <div style="background: url(x.png)"><div style="background: #fff">
          <p>Fine</p><p style="color: #999">Too light</p>
        </div></div>
    """)
    assert len(issues(page)) == 1
    assert reviews(page) == []


@pytest.mark.parametrize("part", ["tr", "thead"])
def test_colour_of_a_table_row_lies_behind_its_cells(snapshot, part):
    page = snapshot(f"""<style>{part} {{ background: #123 }} th {{ color: #fff }}</style>
        <table><thead><tr><th>Day</th><th style="color: #456">Hours</th></tr></thead></table>""")
    (found,) = issues(page)
    assert "Hours" in found.html
    assert found.contrast.background == "#112233"
    assert reviews(page) == []


def test_empty_page_with_a_dark_scheme_is_dark(snapshot):
    style = "<style>:root { color-scheme: dark }</style>"
    html = (
        '<!doctype html><html lang="en">{}<p>Light text</p><p style="color: #333">Dark</p></html>'
    )
    (found,) = issues(snapshot(html=html.format(style)))
    assert "Dark" in found.html


def test_small_icon_beside_the_text_does_not_matter(snapshot):
    style = "background: url(x.svg) no-repeat right; background-size: 12px; padding-right: 16px"
    page = snapshot(f'<a href="/" style="{style}; color: #000">Other website</a>')
    assert color_contrast.check(page) == []


def test_child_outside_its_parent_does_not_use_its_background(snapshot):
    # Nearly white text hangs below its black parent, on the white page: it cannot be read.
    page = snapshot("""
        <div style="background: #000; height: 20px; position: relative">
          <p style="color: #eee; position: absolute; top: 60px; margin: 0">Text</p>
        </div>
    """)
    (found,) = issues(page)
    assert found.contrast.background == "#ffffff"


def test_text_of_input_buttons_is_checked(snapshot):
    html = '<input type="submit" value="Send" style="color: #fff; background: #fc0">'
    assert len(issues(snapshot(html))) == 1


def test_faded_text_is_measured_after_its_animation(snapshot):
    page = snapshot("""
        <style>@keyframes in { from { opacity: 0.1 } to { opacity: 1 } }
        p { animation: in 60s both }</style><p>Appears slowly</p>
    """)
    assert issues(page) == []
