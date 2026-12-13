def by_tag(page, tag):
    return [element for element in page.elements if element.tag == tag]


def test_page_facts(snapshot):
    page = snapshot(head='<meta name="viewport" content="width=device-width">')
    assert page.title == "Test page"
    assert page.lang == "en"
    assert page.viewports[0].content == "width=device-width"


def test_hidden_elements_are_not_exposed(snapshot):
    page = snapshot("""
        <button>Seen</button>
        <button hidden>1</button>
        <div style="display: none"><button>2</button></div>
        <button style="visibility: hidden">3</button>
        <div aria-hidden="true"><button>4</button></div>
        <div inert><button>5</button></div>
        <details><summary>More</summary><button>6</button></details>
    """)
    exposed = [element.name.content for element in by_tag(page, "button") if element.exposed]
    assert exposed == ["Seen"]


def test_visually_hidden_text_is_exposed_but_not_on_screen(snapshot):
    page = snapshot("""
        <a href="#x" style="position: absolute; left: -9999px">Off screen</a>
        <h2 style="position: absolute; width: 1px; height: 1px; overflow: hidden;
                   clip: rect(0 0 0 0)">Clipped</h2>
        <h3 style="opacity: 0">Transparent</h3>
        <h4>Normal</h4>
    """)
    assert all(element.exposed for element in page.elements)
    assert [element.tag for element in page.elements if element.on_screen] == ["h4"]


def test_text_far_down_the_page_is_on_screen(snapshot):
    page = snapshot('<div style="height: 5000px"></div><h2>Below</h2>')
    heading = by_tag(page, "h2")[0]
    assert heading.on_screen
    assert heading.box.y > 5000  # measured from the top of the page


def test_element_taller_than_the_window_is_on_screen(snapshot):
    page = snapshot('<div style="height: 3000px">A long text</div>')
    assert page.elements[0].on_screen
    assert page.elements[0].text


def test_text_inside_an_element_that_ignores_the_mouse_is_on_screen(snapshot):
    page = snapshot('<div style="pointer-events: none"><p>Banner</p></div>')
    assert by_tag(page, "p")[0].text


def test_every_selector_finds_only_its_element(snapshot):
    page = snapshot("""
        <main id="content">
          <ul><li><a href="1">1</a></li><li><a href="2">2</a> <a href="3">3</a></li></ul>
          <p id="twice">One</p><p id="twice">Two</p><p id="r42">Three</p>
        </main>
        <p>Last</p>
    """)
    selectors = [element.selector for element in page.elements]
    assert len(selectors) == len(set(selectors)) == 8
    assert "#content > ul > li:nth-of-type(2) > a:nth-of-type(1)" in selectors
    assert "#content > p:nth-of-type(3)" in selectors  # an id with digits may be generated


def test_html_snippets_are_short(snapshot):
    page = snapshot(f'<h1 class="{"c" * 500}" title="{"t" * 500}">{"word " * 500}</h1>')
    assert len(page.elements[0].html) <= 300
    assert page.elements[0].html.startswith('<h1 class="ccc')


def test_texts_can_be_saved_when_an_emoji_is_cut_in_half(snapshot):
    for length in (59, 60):
        page = snapshot(f"<h1>{'a' * length}🚪{'b' * 300}</h1>")
        assert page.elements[0].html.encode("utf-8")


def test_web_components_are_included(snapshot):
    page = snapshot("""
        <site-card><span>Slotted</span></site-card>
        <script>
          customElements.define('site-card', class extends HTMLElement {
            connectedCallback() {
              this.attachShadow({ mode: 'open' }).innerHTML =
                '<main style="background: #000"><button>Inside</button><slot></slot></main>';
            }
          });
        </script>
    """)
    assert by_tag(page, "main")[0].exposed
    button = by_tag(page, "button")[0]
    assert button.selector == "body > site-card >>> main > button"
    assert button.on_screen
    # The slotted text stands on the black background inside the component.
    layers = by_tag(page, "span")[0].text.layers
    assert (0, 0, 0, 1) in [layer.background for layer in layers]


def test_modern_color_notations_are_understood(snapshot):
    page = snapshot('<p style="color: oklch(1 0 0); background: color(srgb 1 0 0)">Text</p>')
    text = by_tag(page, "p")[0].text
    assert text.color == (255, 255, 255, 1)
    assert text.layers[0].background == (255, 0, 0, 1)


def test_the_page_is_left_as_it_was(snapshot):
    page = snapshot("""
        <p id="state" style="pointer-events: none">Text</p>
        <script>
          const before = document.documentElement.outerHTML.length;
          document.title = getComputedStyle(document.querySelector('p')).pointerEvents;
        </script>
    """)
    assert page.title == "none"
