"""Rules about targets, keyboard order and references between elements."""

import time

import pytest

from app.rules import duplicate_id_aria, positive_tabindex, target_size

SMALL = "display: inline-block; width: 16px; height: 16px; border: 0; padding: 0"


def count(rule, page):
    return len(rule.check(page))


def small_buttons(gap):
    return f'<div style="display: flex; gap: {gap}px">' + f'<button style="{SMALL}"></button>' * 2


@pytest.mark.parametrize(("gap", "problems"), [(0, 2), (7, 2), (8, 0), (20, 0)])
def test_small_targets_need_space(snapshot, gap, problems):
    # 16 px wide with a gap of 8 px puts the centres exactly 24 px apart.
    assert count(target_size, snapshot(small_buttons(gap))) == problems


def test_small_target_next_to_a_large_one(snapshot):
    page = snapshot(f"""<div style="display: flex">
        <button style="width: 100px; height: 40px">Large</button><button style="{SMALL}"></button>
    </div>""")
    assert count(target_size, page) == 1


@pytest.mark.parametrize(
    "html",
    [
        # Links in a sentence, even when they follow each other closely.
        '<p>Read <a href="1">one</a>, <a href="2">two</a> or <a href="3">three</a>.</p>',
        # The whole image is clickable, although the link itself is only one line high.
        '<a href="1"><img alt="A" width="90" height="90"></a>'
        '<a href="2"><img alt="B" width="90" height="90"></a>',
        # The label belongs to the target.
        "<style>input { appearance: none; width: 16px; height: 16px } label { display: block; "
        'padding: 6px }</style><label><input type="checkbox"> A</label>'
        '<label><input type="checkbox"> B</label>',
        # The browser's own checkboxes.
        '<div><input type="checkbox"><input type="checkbox"></div>',
        # Hidden and inactive controls.
        f'<div style="display: flex"><button style="{SMALL}" hidden></button>'
        f'<button style="{SMALL}" disabled></button><button style="{SMALL}"></button></div>',
        # A link that covers its whole card.
        '<style>a::after { content: ""; position: absolute; inset: 0 }'
        "div { position: relative; width: 200px; height: 60px }</style>"
        '<div><a href="1">A</a></div><div><a href="2">B</a></div>',
        # Other controls that the browser itself draws this small.
        "<div><select><option>A</select></div><div><select><option>B</select></div>",
        '<div><input type="range"></div><div><input type="range"></div>',
        '<div><input type="file"></div><div><input type="file"></div>',
        # Links that cannot be clicked, such as the current page in a row of page numbers.
        f'<div style="display: flex; pointer-events: none">'
        f'<a href="1" style="{SMALL}"></a><a href="2" style="{SMALL}"></a></div>',
    ],
)
def test_targets_that_are_fine(snapshot, html):
    assert count(target_size, snapshot(html)) == 0


def test_close_menu_links_are_reported(snapshot):
    links = "".join(f'<li><a href="{n}">Item {n}</a></li>' for n in range(3))
    page = snapshot(f'<ul style="line-height: 18px">{links}</ul>')
    findings = target_size.check(page)
    assert len(findings) == 3
    assert "pixels and very close" in findings[0].message


def test_text_in_another_paragraph_does_not_make_a_sentence(snapshot):
    page = snapshot(f"""<button style="{SMALL}"></button><button style="{SMALL}"></button>
        <p>Some words</p>""")
    assert count(target_size, page) == 2


def test_small_target_above_a_wide_one(snapshot):
    """The circle around "Hi" touches the long link, although their middles are far apart."""
    page = snapshot("""<ul style="line-height: 18px">
        <li><a href="1">Hi</a></li><li><a href="2">A link with a much longer text</a></li>
    </ul>""")
    (found,) = target_size.check(page)
    assert "Hi" in found.html


def test_small_target_on_a_very_large_one(snapshot):
    page = snapshot(f"""<a href="1" style="position: absolute; inset: 0 0 auto; height: 5000px">
        </a><button style="{SMALL}; position: absolute; top: 3000px">B</button>""")
    assert count(target_size, page) == 1


def test_a_page_with_thousands_of_links_is_quick(snapshot):
    links = f'<a href="1" style="{SMALL}; margin: 8px"></a>' * 5000
    page = snapshot(f'<div style="line-height: 0">{links}</div>')
    started = time.monotonic()
    assert count(target_size, page) == 0
    assert time.monotonic() - started < 10  # comparing all pairs takes far longer


def test_fixed_bar_is_not_a_neighbour_of_the_page_below(snapshot):
    page = snapshot(f"""
        <div style="position: fixed; top: 8px"><button style="{SMALL}"></button></div>
        <div style="padding-top: 10px"><button style="{SMALL}"></button></div>
    """)
    assert count(target_size, page) == 0


@pytest.mark.parametrize(
    ("html", "problems"),
    [
        ('<button tabindex="3">A</button>', 1),
        ('<div tabindex="1">A</div>', 1),
        ('<button tabindex="0">A</button>', 0),
        ('<button tabindex="-1">A</button>', 0),
        ('<button tabindex="x">A</button>', 0),
        ('<button tabindex="3" hidden>A</button>', 0),
    ],
)
def test_tabindex(snapshot, html, problems):
    assert count(positive_tabindex, snapshot(html)) == problems


@pytest.mark.parametrize(
    "html",
    [
        '<label for="x">Name</label><input id="y">',
        '<label for="x">Name</label><input id="x"><input id="x">',
        '<input aria-labelledby="nothing">',
        '<input aria-describedby="hint"><p id="hint">A</p><p id="hint">B</p>',
        '<p id="a">A</p><input aria-labelledby="a missing">',
    ],
)
def test_broken_references(snapshot, html):
    findings = duplicate_id_aria.check(snapshot(html))
    assert [found.needs_review for found in findings] == [False]


@pytest.mark.parametrize(
    "html",
    [
        '<label for="x">Name</label><input id="x">',
        '<p id="a">A</p><p id="b">B</p><input aria-labelledby="a b">',
        '<p id="a" hidden>A</p><input aria-describedby="a">',
        '<p id="same">A</p><p id="same">B</p>',  # repeated, but nothing points to it
        '<button aria-expanded="false" aria-controls="menu">Menu</button>',
        '<div hidden><label for="x">Name</label></div>',
        "<label>Name <input></label>",
    ],
)
def test_references_that_are_fine(snapshot, html):
    assert duplicate_id_aria.check(snapshot(html)) == []


def test_open_widget_without_its_part_needs_a_person(snapshot):
    page = snapshot('<button aria-expanded="true" aria-controls="menu">Menu</button>')
    assert [found.needs_review for found in duplicate_id_aria.check(page)] == [True]
