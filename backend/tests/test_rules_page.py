"""Rules about the page as a whole: language, title, zoom, headings and landmarks."""

import pytest

from app.rules import heading_order, html_lang, landmark_main, page_title, viewport_zoom


@pytest.mark.parametrize("lang", ["en", "EN", "pt-BR", "zh-Hans-CN", "de-1996", "haw", "es-419"])
def test_valid_languages(lang):
    assert html_lang.is_valid_language(lang)


@pytest.mark.parametrize("lang", ["english", "en_US", "jp", "cn", "xx", "e", "en-", "{{ lang }}"])
def test_invalid_languages(lang):
    assert not html_lang.is_valid_language(lang)


@pytest.mark.parametrize(
    ("tag", "problems"),
    [("<html>", 1), ('<html lang="">', 1), ('<html lang="jp">', 1), ('<html lang="ja">', 0)],
)
def test_page_language(snapshot, tag, problems):
    findings = html_lang.check(snapshot(html=f"<!doctype html>{tag}<title>T</title>"))
    assert len(findings) == problems
    if findings:
        assert findings[0].html == tag.replace(' lang=""', " lang")
        assert findings[0].element is None


@pytest.mark.parametrize(
    ("head", "problems"),
    [("", 1), ("<title> </title>", 1), ("<title>Home</title>", 0)],
)
def test_title(snapshot, head, problems):
    page = snapshot(html=f'<!doctype html><html lang="en"><head>{head}</head>')
    assert len(page_title.check(page)) == problems


def test_title_of_a_drawing_is_not_the_page_title(snapshot):
    page = snapshot(html="<!doctype html><body><svg><title>Logo</title></svg>")
    assert len(page_title.check(page)) == 1


@pytest.mark.parametrize(
    ("content", "blocked"),
    [
        ("width=device-width, initial-scale=1", False),
        ("width=device-width, maximum-scale=5", False),
        ("width=device-width, maximum-scale=2", False),
        ("width=device-width, user-scalable=yes", False),
        ("width=device-width, maximum-scale=oops", False),
        ("width=device-width, user-scalable=no", True),
        ("width=device-width; User-Scalable = NO", True),
        ("width=device-width, user-scalable=0", True),
        ("width=device-width, maximum-scale=1.0", True),
        ("width=device-width maximum-scale=1", True),  # spaces are enough between settings
    ],
)
def test_zoom(snapshot, content, blocked):
    page = snapshot(head=f'<meta name="viewport" content="{content}">')
    assert bool(viewport_zoom.check(page)) == blocked


def messages(page):
    return [finding.message for finding in heading_order.check(page)]


@pytest.mark.parametrize(
    "html",
    [
        "<h1>A</h1><h2>B</h2><h3>C</h3><h2>D</h2>",
        "<h2>Menu</h2><h1>A</h1><h2>B</h2>",
        "<h1>A</h1><h2>B</h2><h3>C</h3><h4>D</h4><h1>E</h1>",
        '<div role="heading" aria-level="1">A</div><div role="heading">B</div>',
        '<h1><img src="x.svg" alt="Library"></h1>',
        "<h1>A</h1><h4 hidden>Hidden</h4>",
        '<h1>A</h1><h5 role="presentation">Not a heading</h5>',
        '<h1 style="position: absolute; left: -9999px">A</h1><h2>B</h2>',
    ],
)
def test_good_headings(snapshot, html):
    assert messages(snapshot(html)) == []


def test_no_main_heading(snapshot):
    assert messages(snapshot("<h2>A</h2>")) == ["The page has no main heading (h1)."]


def test_hidden_main_heading_does_not_count(snapshot):
    assert messages(snapshot("<h1 hidden>A</h1>")) == ["The page has no main heading (h1)."]


def test_skipped_level(snapshot):
    page = snapshot("<h1>A</h1><h2>B</h2><h4>C</h4><h4>D</h4>")
    assert messages(page) == ["This heading jumps from level 2 to level 4."]


def test_empty_heading(snapshot):
    assert messages(snapshot('<h1>A</h1><h2 style="height: 20px"> </h2>')) == [
        "This heading is empty."
    ]


@pytest.mark.parametrize(
    ("html", "problems"),
    [
        ("<main>Text</main>", 0),
        ('<div role="main">Text</div>', 0),
        ("<main></main>", 0),
        ("<div>Text</div>", 1),
        ("<main hidden>Text</main>", 1),
    ],
)
def test_main_landmark(snapshot, html, problems):
    assert len(landmark_main.check(snapshot(html))) == problems
