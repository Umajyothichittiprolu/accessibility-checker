"""Rules about accessible names. Each small page is shown in the real browser first."""

import pytest

from app.rules import button_name, form_label, image_alt, link_name


def count(rule, page):
    return len(rule.check(page))


@pytest.mark.parametrize(
    "html",
    [
        '<img src="x.jpg" width="50" height="50">',
        '<input type="image" src="x.jpg">',
        '<div role="img" style="width: 50px; height: 50px"></div>',
        '<svg role="img" width="50" height="50"><circle r="9"/></svg>',
        '<div role="img">★★★</div>',
        '<a href="/">Home <img src="x.jpg" width="50" height="50"></a>',
    ],
)
def test_image_without_alternative(snapshot, html):
    assert count(image_alt, snapshot(html)) == 1


@pytest.mark.parametrize(
    "html",
    [
        '<img src="x.jpg" alt="A red door">',
        '<img src="x.jpg" alt="">',
        '<img src="x.jpg" role="presentation">',
        '<img src="x.jpg" title="A red door">',
        '<img src="x.jpg" aria-label="A red door">',
        '<p id="name">A red door</p><img src="x.jpg" aria-labelledby="name">',
        '<div aria-hidden="true"><img src="x.jpg" width="50" height="50"></div>',
        '<img src="x.jpg" width="50" height="50" style="display: none">',
        '<img src="pixel.gif" width="1" height="1">',
        '<button aria-label="Open"><img src="x.jpg" width="50" height="50"></button>',
        '<svg role="img" width="50" height="50"><title>Logo</title></svg>',
        '<svg width="50" height="50"><circle r="9"/></svg>',
        '<input type="image" src="x.jpg" alt="Search">',
    ],
)
def test_image_that_is_fine(snapshot, html):
    assert count(image_alt, snapshot(html)) == 0


@pytest.mark.parametrize(
    "html",
    [
        "<input>",
        '<input type="email">',
        '<input placeholder="Email">',
        '<input type="checkbox">',
        "<select><option>One</option></select>",
        "<textarea></textarea>",
        '<label for="other">Name</label><input id="this">',
        "<label><select><option>One</option></select></label>",
        '<label></label><input type="checkbox" style="opacity: 0; position: absolute">',
    ],
)
def test_field_without_label(snapshot, html):
    assert count(form_label, snapshot(html)) == 1


@pytest.mark.parametrize(
    "html",
    [
        '<label for="a">Name</label><input id="a">',
        "<label>Name <input></label>",
        "<label>Size <select><option>One</option></select></label>",
        '<input aria-label="Name">',
        '<span id="b">Name</span><input aria-labelledby="b">',
        '<span id="c" hidden>Name</span><input aria-labelledby="c">',
        '<input title="Name">',
        '<label for="d" style="position: absolute; width: 1px; height: 1px; overflow: hidden">'
        'Name</label><input id="d">',
        '<label for="e"><img src="x.svg" alt="Search"></label><input id="e">',
        '<input type="hidden">',
        '<input type="submit">',
        "<input hidden>",
        '<div aria-hidden="true"><input></div>',
    ],
)
def test_field_that_is_fine(snapshot, html):
    assert count(form_label, snapshot(html)) == 0


def test_placeholder_gets_its_own_explanation(snapshot):
    assert "placeholder" in form_label.check(snapshot('<input placeholder="Email">'))[0].message


def test_message_says_when_the_element_is_not_on_the_screen(snapshot):
    page = snapshot('<input style="position: absolute; left: -9999px">')
    assert "screen readers still find it" in form_label.check(page)[0].message


@pytest.mark.parametrize(
    "html",
    [
        "<button></button>",
        '<button><svg width="20" height="20"><path d="M0 0"/></svg></button>',
        '<button><img src="x.svg" alt=""></button>',
        '<button><span aria-hidden="true">×</span></button>',
        '<div role="button" tabindex="0" style="height: 20px"></div>',
        '<input type="button">',
        "<style>.i::before { content: '\\e001' }</style><button><i class='i'></i></button>",
    ],
)
def test_button_without_name(snapshot, html):
    assert count(button_name, snapshot(html)) == 1


@pytest.mark.parametrize(
    "html",
    [
        "<button>Save</button>",
        '<button aria-label="Close">×</button>',
        '<button title="Close"></button>',
        '<button><img src="x.svg" alt="Close"></button>',
        "<button><svg><title>Close</title><path/></svg></button>",
        '<button><svg aria-label="Close"></svg></button>',
        '<button><svg aria-labelledby="t"><title id="t">Close</title></svg></button>',
        '<h2 id="h">Delete</h2><button aria-labelledby="h"></button>',
        '<button><span style="position: absolute; width: 1px; height: 1px; overflow: hidden; '
        'clip: rect(0, 0, 0, 0)">Close</span></button>',
        '<input type="submit">',
        '<input type="button" value="Go">',
        '<div role="button">Go</div>',
        '<label>Go <button type="button"></button></label>',
        "<button hidden></button>",
        "<style>.t::after { content: 'Menu' }</style><button class='t'></button>",
    ],
)
def test_button_that_is_fine(snapshot, html):
    assert count(button_name, snapshot(html)) == 0


@pytest.mark.parametrize(
    "html",
    [
        '<a href="/"></a>',
        '<a href="/"><img src="x.svg" alt=""></a>',
        '<a href="/"><svg width="9" height="9"></svg></a>',
        '<a href="/"><span style="display: none">Home</span></a>',
        '<span role="link" tabindex="0"></span>',
        '<a href="/">&#8203;</a>',  # a zero-width space
        '<a href="/"><video>Your browser cannot play this</video></a>',
        "<style>a::before { content: '★' / '' }</style><a href='/'></a>",
    ],
)
def test_link_without_name(snapshot, html):
    assert count(link_name, snapshot(html)) == 1


@pytest.mark.parametrize(
    "html",
    [
        '<a href="/">Home</a>',
        '<a href="/"><img src="x.svg" alt="Home"></a>',
        '<a href="/" aria-label="Home"><svg></svg></a>',
        '<a href="/"><span><span>Home</span></span></a>',
        '<a id="anchor"></a>',
        '<a href="/" aria-hidden="true" tabindex="-1"></a>',
        '<a id="self" href="/" aria-label="Read more" aria-labelledby="self title"></a>'
        '<h2 id="title">News</h2>',
        '<a href="/"><input type="button" value="Home"></a>',
        "<style>a::before { content: '★' / 'Favourites' }</style><a href='/'></a>",
        "<style>a::before { content: counter(note) }</style><a href='/'></a>",
    ],
)
def test_link_that_is_fine(snapshot, html):
    assert count(link_name, snapshot(html)) == 0
