/*
 * Runs inside the scanned page and collects facts about it. It makes no judgements:
 * the rules in app/rules decide what is a problem. The matching Python types are in snapshot.py.
 *
 * Two words are used with care:
 *   exposed  = a screen reader can reach the element
 *   onScreen = a person looking at the page can see the element
 */
() => {
  const MAX_ELEMENTS = 20000;
  const MAX_REFERENCES = 50; // ids in one attribute
  const SKIPPED = new Set(['script', 'style', 'noscript', 'template', 'head']);
  const FORM_CONTROLS = new Set(['input', 'select', 'textarea']);
  // What is inside these is shown only by browsers that do not know the element.
  const FALLBACK_ONLY = new Set(['video', 'audio', 'iframe']);
  const PICTURES = new Set(['img', 'video', 'canvas', 'svg', 'iframe', 'object', 'embed']);

  const NAMED =
    'img, svg, input, select, textarea, button, a[href], h1, h2, h3, h4, h5, h6,' +
    '[role="img"], [role="button"], [role="link"], [role="heading"]';
  const TARGETS =
    'a[href], button, input:not([type="hidden"]), select, textarea, summary,' +
    '[role="button"], [role="link"], [role="checkbox"], [role="radio"], [role="switch"],' +
    '[role="tab"], [role="menuitem"]';
  // Screen readers read these as one thing, so what is inside them is not announced by itself.
  const CLOSED_CONTROLS =
    'button, [role="button"], [role="img"], [role="tab"], [role="switch"], [role="checkbox"]';
  const REFERENCES = [
    'aria-labelledby', 'aria-describedby', 'aria-details', 'aria-errormessage',
    'aria-controls', 'aria-owns', 'aria-flowto', 'aria-activedescendant',
  ];
  const KEPT_ATTRIBUTES = [
    'role', 'alt', 'title', 'type', 'tabindex', 'placeholder', 'href',
    'aria-label', 'aria-level', 'aria-expanded', 'aria-haspopup', 'aria-selected', 'aria-invalid',
  ];

  // ---------- Walking the page, including web components ----------

  const parentOf = new Map();

  /** The children as they are drawn: inside shadow roots and slots too. */
  function childNodesOf(element) {
    if (element.shadowRoot) return [...element.shadowRoot.childNodes];
    if (element.localName === 'slot' && element.assignedNodes().length) {
      return element.assignedNodes();
    }
    return [...element.childNodes];
  }

  function chainOf(element) {
    const chain = [];
    for (let node = element; node; node = parentOf.get(node)) chain.push(node);
    return chain;
  }

  function isRendered(element) {
    // display: contents has no box of its own, but its children are shown.
    if (getComputedStyle(element).display === 'contents') {
      const parent = element.assignedSlot || element.parentElement;
      return !parent || isRendered(parent);
    }
    return element.checkVisibility({ visibilityProperty: true });
  }

  const isInputButton = (element) =>
    element.localName === 'input' && ['submit', 'button', 'reset'].includes(element.type);

  /** Shorten a text. toWellFormed repairs an emoji that was cut in half. */
  const clip = (text, length) => text.slice(0, length).toWellFormed();

  // ---------- Describing one element ----------

  const idCounts = new Map();

  function countOfId(root, id) {
    if (!idCounts.has(root)) {
      const counts = new Map();
      for (const element of root.querySelectorAll('[id]')) {
        counts.set(element.id, (counts.get(element.id) || 0) + 1);
      }
      idCounts.set(root, counts);
    }
    return idCounts.get(root).get(id) || 0;
  }

  /** A CSS selector that matches only this element. */
  function selectorFor(element) {
    const root = element.getRootNode();
    const parts = [];
    for (let node = element; node; node = node.parentElement) {
      // Ids with digits are often generated anew on every visit, so they make poor addresses.
      if (/^[a-z][a-z_-]*$/i.test(node.id) && countOfId(root, node.id) === 1) {
        parts.unshift(`#${node.id}`);
        break;
      }
      const siblings = [...(node.parentNode?.children || [])].filter(
        (sibling) => sibling.localName === node.localName,
      );
      const name = CSS.escape(node.localName);
      parts.unshift(
        siblings.length > 1 ? `${name}:nth-of-type(${siblings.indexOf(node) + 1})` : name,
      );
      if (node === document.body) break;
    }
    const path = parts.join(' > ');
    return root.host ? `${selectorFor(root.host)} >>> ${path}` : path;
  }

  /** The opening tag and a little text. The whole element could be as large as the page. */
  function snippetOf(element) {
    const attributes = [...element.attributes]
      .map(({ name, value }) => {
        const short = value.length > 80 ? `${value.slice(0, 80)}…` : value;
        return value ? ` ${name}="${short}"` : ` ${name}`;
      })
      .join('');
    const text = (element.childNodes.length ? element.textContent : '').trim().replace(/\s+/g, ' ');
    const inside = text.length > 60 ? `${text.slice(0, 60)}…` : text;
    const end = element.childNodes.length ? `${inside || '…'}</${element.localName}>` : '';
    return clip(`<${element.localName}${attributes}>${end}`, 300);
  }

  function boxOf(element) {
    const rect = element.getBoundingClientRect();
    return {
      x: rect.left + window.scrollX,
      y: rect.top + window.scrollY,
      width: rect.width,
      height: rect.height,
    };
  }

  function union(first, second) {
    if (!second.width || !second.height) return first;
    if (!first.width || !first.height) return second;
    const x = Math.min(first.x, second.x);
    const y = Math.min(first.y, second.y);
    return {
      x,
      y,
      width: Math.max(first.x + first.width, second.x + second.width) - x,
      height: Math.max(first.y + first.height, second.y + second.height) - y,
    };
  }

  // ---------- Accessible names: the words a screen reader announces ----------

  /**
   * Leave out characters that nobody hears: the "private" ones that icon fonts use,
   * and invisible ones such as the zero-width space.
   */
  const spoken = (text) => text.replace(/[\p{Co}\u00ad\u200b-\u200d\u2060\ufeff]/gu, '');

  function pseudoText(element, which) {
    const { content } = getComputedStyle(element, which);
    // A counter shows a number or letter. Scripts cannot read which one, but it is a text.
    if (content.includes('counter')) return '1';
    // CSS can give generated content its own text alternative: content: "★" / "Favourite"
    const match = / \/ "(.*)"$/s.exec(content) || /^"(.*)"/s.exec(content);
    return match ? spoken(match[1]) : '';
  }

  function svgText(svg) {
    const title = svg.querySelector('title')?.textContent.trim();
    return title || [...svg.querySelectorAll('text')].map((node) => node.textContent).join(' ');
  }

  function textOf(node, { includeHidden = false, followReferences = true } = {}) {
    if (node.nodeType === Node.TEXT_NODE) return spoken(node.data);
    if (node.nodeType !== Node.ELEMENT_NODE) return '';
    if (SKIPPED.has(node.localName) || FALLBACK_ONLY.has(node.localName)) return '';
    const hidden = node.getAttribute('aria-hidden') === 'true' || !isRendered(node);
    if (hidden && !includeHidden) return '';

    if (followReferences && node.hasAttribute('aria-labelledby')) {
      const text = labelledByText(node);
      if (text) return text;
    }
    const label = node.getAttribute('aria-label')?.trim();
    if (label) return label;
    if (node.localName === 'img') return node.alt || node.title;
    if (node.localName === 'svg') return svgText(node);
    if (isInputButton(node)) return node.value;
    // A label may wrap its own field; the field's options are not part of the label.
    if (FORM_CONTROLS.has(node.localName)) return '';

    const inside = childNodesOf(node)
      .map((child) => textOf(child, { includeHidden, followReferences }))
      .join(' ');
    const text = `${pseudoText(node, '::before')} ${inside} ${pseudoText(node, '::after')}`;
    return text.trim() ? text : node.getAttribute('title') || '';
  }

  /** The text of an element that another element points to. It counts even when hidden. */
  function referencedText(element) {
    const hidden = element.closest('[aria-hidden="true"]') || !isRendered(element);
    return textOf(element, { includeHidden: Boolean(hidden), followReferences: false });
  }

  function labelledByText(element) {
    const root = element.getRootNode();
    return (element.getAttribute('aria-labelledby') || '')
      .split(/\s+/)
      .map((id) => (id && root.getElementById(id) ? referencedText(root.getElementById(id)) : ''))
      .join(' ')
      .trim();
  }

  function namePartsOf(element) {
    const short = (text) => clip(text.trim().replace(/\s+/g, ' '), 200);
    const inside = () => childNodesOf(element).map((child) => textOf(child)).join(' ');
    let content = '';
    if (element.localName === 'svg') {
      content = svgText(element);
    } else if (!FORM_CONTROLS.has(element.localName) && element.getAttribute('role') !== 'img') {
      // Text inside role="img" is part of the picture, so it is not a name.
      content = `${pseudoText(element, '::before')} ${inside()} ${pseudoText(element, '::after')}`;
    }
    return {
      labelledby: short(labelledByText(element)),
      ariaLabel: short(element.getAttribute('aria-label') || ''),
      label: short([...(element.labels || [])].map(referencedText).join(' ')),
      value: element.localName === 'input' ? short(element.getAttribute('value') || '') : '',
      content: short(content),
    };
  }

  function referencesOf(element) {
    const root = element.getRootNode();
    const found = [];
    const add = (attribute) => {
      const ids = (element.getAttribute(attribute) || '').split(/\s+/).filter(Boolean);
      for (const id of ids.slice(0, MAX_REFERENCES)) {
        found.push({ attribute, id: clip(id, 100), matches: countOfId(root, id) });
      }
    };
    if (element.localName === 'label') add('for');
    REFERENCES.forEach(add);
    return found;
  }

  // ---------- Colours ----------

  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const pen = canvas.getContext('2d', { willReadFrequently: true });

  /** Any CSS colour as [red, green, blue, alpha]. */
  function toRgba(css) {
    const match = /^rgba?\((\d+), (\d+), (\d+)(?:, ([\d.]+))?\)$/.exec(css);
    if (match) return [+match[1], +match[2], +match[3], match[4] === undefined ? 1 : +match[4]];
    // Newer notations such as oklch(): paint one pixel and read it back.
    pen.clearRect(0, 0, 1, 1);
    pen.fillStyle = css;
    pen.fillRect(0, 0, 1, 1);
    const [red, green, blue, alpha] = pen.getImageData(0, 0, 1, 1).data;
    return [red, green, blue, alpha / 255];
  }

  /** Does ::before or ::after paint over at least half of the element, like a photo overlay? */
  function hasPaintedPseudo(element) {
    const box = element.getBoundingClientRect();
    return ['::before', '::after'].some((which) => {
      const style = getComputedStyle(element, which);
      if (style.content === 'none' || style.display === 'none') return false;
      const paints = toRgba(style.backgroundColor)[3] > 0 || hasBackgroundImage(style);
      return (
        paints &&
        parseFloat(style.width) >= box.width / 2 &&
        parseFloat(style.height) >= box.height / 2
      );
    });
  }

  /** A picture behind the text. A small icon beside the text does not count. */
  function hasBackgroundImage(style) {
    const isSmallIcon =
      style.backgroundRepeat === 'no-repeat' && parseFloat(style.backgroundSize) <= 32;
    return style.backgroundImage !== 'none' && !isSmallIcon;
  }

  const paintCache = new Map();
  let emptyPageColor; // filled in below

  function paintOf(element) {
    if (!paintCache.has(element)) {
      const style = getComputedStyle(element);
      paintCache.set(element, {
        background: toRgba(style.backgroundColor),
        opacity: Number(style.opacity),
        image: hasBackgroundImage(style) || hasPaintedPseudo(element),
        effects:
          style.mixBlendMode !== 'normal' ||
          style.filter !== 'none' ||
          style.backdropFilter !== 'none',
      });
    }
    return paintCache.get(element);
  }

  const isInactive = (element) =>
    Boolean(
      element.closest(':disabled, [aria-disabled="true"]') ||
        element.closest('label')?.control?.disabled,
    );

  const ownTextNodes = (element) =>
    [...element.childNodes].filter(
      (node) => node.nodeType === Node.TEXT_NODE && /[\p{L}\p{N}]/u.test(node.data),
    );

  function textRectOf(element) {
    if (element.localName === 'input') return element.getBoundingClientRect();
    const range = document.createRange();
    for (const node of ownTextNodes(element)) {
      range.selectNodeContents(node);
      const rect = [...range.getClientRects()].find((line) => line.width > 1 && line.height > 1);
      if (rect) return rect;
    }
    return null;
  }

  /** The middle of a rectangle, after scrolling it into view. */
  function pointIn(getRect) {
    let rect = getRect();
    if (!rect) return null;
    if (rect.top < 0 || rect.bottom > window.innerHeight) {
      const middle = rect.top + window.scrollY + rect.height / 2;
      const top = middle - window.innerHeight / 2;
      window.scrollTo({ top, behavior: 'instant' });
      rect = getRect();
    }
    return [rect.left + rect.width / 2, rect.top + rect.height / 2];
  }

  /** Everything the browser draws at a point, from front to back. */
  function elementsAt(root, point) {
    return root.elementsFromPoint(...point).flatMap((node) => {
      if (getComputedStyle(node).display !== 'table-cell') return [node];
      // The browser leaves out table rows, although their colour lies behind the cells.
      const rows = [];
      let parent = parentOf.get(node);
      while (parent && /^table-(row|header|footer)/.test(getComputedStyle(parent).display)) {
        rows.push(parent);
        parent = parentOf.get(parent);
      }
      return [node, ...rows];
    });
  }

  /** Does something that is not a parent lie between the text and its solid background? */
  function hasStrangerBehind(below, chain) {
    for (const node of below) {
      const paint = paintOf(node);
      if (chain.includes(node)) {
        if (paint.background[3] === 1 && paint.opacity === 1) return false;
      } else if (PICTURES.has(node.localName) || paint.background[3] > 0 || paint.image) {
        return true;
      }
    }
    return false;
  }

  function textFactsOf(element) {
    const style = getComputedStyle(element);
    const point = pointIn(() => textRectOf(element));
    if (!point || !element.getRootNode().elementsFromPoint(...point).includes(element)) {
      return null; // clipped, or moved off the screen
    }

    // Everything the browser draws below the text at that point. A web component has its own
    // list, so ask each one that the text is in.
    const chain = chainOf(element);
    const behind = new Set();
    let overlaps = false;
    for (const root of new Set(chain.map((node) => node.getRootNode()))) {
      const stack = elementsAt(root, point);
      const below = stack.slice(stack.findIndex((node) => chain.includes(node)));
      below.forEach((node) => behind.add(node));
      overlaps ||= hasStrangerBehind(below, chain);
    }
    const isPage = (node) => node === document.body || node === document.documentElement;

    const layers = chain.map((node) => {
      const paint = paintOf(node);
      // A parent's background counts only where it really lies behind the text.
      const counts = behind.has(node) || isPage(node);
      return {
        background: counts ? paint.background : [0, 0, 0, 0],
        opacity: paint.opacity,
        image: counts && paint.image,
      };
    });

    // Last comes the empty page itself: white, or nearly black if the page asks for a dark scheme.
    layers.push({ background: emptyPageColor, opacity: 1, image: false });

    return {
      color: toRgba(style.webkitTextFillColor),
      fontSize: parseFloat(style.fontSize),
      fontWeight: Number(style.fontWeight),
      layers,
      overlaps,
      effects:
        style.textShadow !== 'none' ||
        style.backgroundClip.includes('text') ||
        chain.some((node) => paintOf(node).effects),
      inactive: isInactive(element),
    };
  }

  // ---------- Touch targets ----------

  /** Is this a link in the middle of a sentence? Its height then follows the line of text. */
  function isInSentence(element) {
    const isInline = (node) => getComputedStyle(node).display.startsWith('inline');
    if (!isInline(element)) return false;
    let block = element.parentElement;
    while (block && isInline(block)) block = block.parentElement;
    if (!block) return false;
    // Look for words on the same lines: not in paragraphs inside the block, or in other links.
    const words = document.createTreeWalker(block, NodeFilter.SHOW_ALL, (node) => {
      if (node.nodeType === Node.TEXT_NODE && /[\p{L}\p{N}]/u.test(node.data)) {
        return NodeFilter.FILTER_ACCEPT;
      }
      const isOther =
        node.nodeType === Node.ELEMENT_NODE && (!isInline(node) || node.matches(TARGETS));
      return isOther ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_SKIP;
    });
    return words.nextNode() !== null;
  }

  /** Controls that still have the browser's own look are exempt from the size rule. */
  function hasBrowserLook(element) {
    const style = getComputedStyle(element);
    const { type } = element;
    if (type === 'file' || element.localName === 'select') {
      return style.fontSize === '13.3333px' && style.paddingTop === '0px';
    }
    if (style.appearance === 'none') return false;
    if (type === 'checkbox' || type === 'radio') return element.offsetWidth <= 13;
    if (type === 'range') return element.offsetHeight === 16;
    return ['inset', 'outset'].includes(style.borderTopStyle);
  }

  function targetFactsOf(element, isFixed) {
    let box = boxOf(element);
    if (box.width < 24 || box.height < 24) {
      // The clickable area also covers what is inside, and the label of a checkbox.
      for (const inner of element.querySelectorAll('*')) {
        if (isRendered(inner)) box = union(box, boxOf(inner));
      }
      if (element.type === 'checkbox' || element.type === 'radio') {
        for (const label of element.labels) box = union(box, boxOf(label));
      }
      for (const which of ['::before', '::after']) {
        const style = getComputedStyle(element, which);
        if (style.content !== 'none' && style.position === 'absolute') {
          box.width = Math.max(box.width, parseFloat(style.width) || 0);
          box.height = Math.max(box.height, parseFloat(style.height) || 0);
        }
      }
    }
    const small = box.width < 24 || box.height < 24;
    return {
      box,
      fixed: isFixed,
      inSentence: small && isInSentence(element),
      browserLook: small && hasBrowserLook(element),
      inactive: isInactive(element) || getComputedStyle(element).pointerEvents === 'none',
    };
  }

  // ---------- Putting it together ----------

  const collected = [];

  function visit(element, { isHidden, isInvisible, isFixed, isInsideControl, isInsideTarget }) {
    if (SKIPPED.has(element.localName)) return;
    if (parentOf.size > MAX_ELEMENTS) throw new Error('TOO_MANY_ELEMENTS');

    const style = getComputedStyle(element);
    if (style.display === 'none') return;
    isHidden ||= element.getAttribute('aria-hidden') === 'true' || element.inert;
    isInvisible ||= Number(style.opacity) === 0;
    isFixed ||= style.position === 'fixed' || style.position === 'sticky';

    const rendered = isRendered(element);
    const isTarget = element.matches(TARGETS);
    collected.push({
      element,
      exposed: rendered && !isHidden,
      canBeSeen: rendered && !isInvisible,
      isFixed,
      isInsideControl,
      isNamed: element.matches(NAMED),
      isTarget: isTarget && !isInsideTarget,
      hasText: ownTextNodes(element).length > 0 || isInputButton(element),
    });

    if (element.localName === 'svg') return; // its parts are one picture
    isInsideControl ||= element.matches(CLOSED_CONTROLS);
    isInsideTarget ||= isTarget;
    for (const child of childNodesOf(element)) {
      if (child.nodeType !== Node.ELEMENT_NODE) continue;
      parentOf.set(child, element);
      visit(child, { isHidden, isInvisible, isFixed, isInsideControl, isInsideTarget });
    }
  }

  function factsOf(item) {
    const { element } = item;
    const attributes = {};
    for (const name of KEPT_ATTRIBUTES) {
      if (element.hasAttribute(name)) attributes[name] = clip(element.getAttribute(name), 200);
    }
    const references = referencesOf(element);
    const isMain = element.localName === 'main' || attributes.role === 'main';
    const isUseful =
      item.isNamed || item.isTarget || item.hasText || isMain ||
      references.length > 0 || 'tabindex' in attributes;
    if (!isUseful) return null;

    return {
      tag: element.localName,
      selector: clip(selectorFor(element), 1000),
      html: snippetOf(element),
      attributes,
      exposed: item.exposed,
      onScreen: false, // filled in below
      insideControl: item.isInsideControl,
      box: boxOf(element),
      name: item.isNamed ? namePartsOf(element) : null,
      references,
      text: null,
      target: item.isTarget ? targetFactsOf(element, item.isFixed) : null,
    };
  }

  // Let animations jump to their end, so that half-faded text is not measured.
  for (const animation of document.getAnimations()) {
    try {
      animation.finish();
    } catch {
      animation.cancel(); // it repeats for ever
    }
  }

  window.scrollTo({ top: 0, behavior: 'instant' });
  visit(document.documentElement, {});
  const facts = collected.map((item) => ({ ...item, facts: factsOf(item) }));

  // Two styles for a moment: elementsFromPoint skips elements that ignore the mouse, so switch
  // that off, and an outline colour that nobody sees tells us the colour of an empty page.
  const helper = new CSSStyleSheet();
  helper.replaceSync(
    '* { pointer-events: auto !important; } :root { outline-color: Canvas !important; }',
  );
  const roots = new Set(collected.map(({ element }) => element.getRootNode()));
  for (const root of roots) root.adoptedStyleSheets = [...root.adoptedStyleSheets, helper];
  emptyPageColor = toRgba(getComputedStyle(document.documentElement).outlineColor);

  for (const { element, canBeSeen, hasText, facts: found } of facts) {
    if (!found || !canBeSeen) continue;
    const visibleRect = () =>
      [...element.getClientRects()].find((rect) => rect.width > 1 && rect.height > 1);
    const point = pointIn(visibleRect);
    found.onScreen =
      point !== null &&
      element.getRootNode().elementsFromPoint(...point).some((node) => element.contains(node));
    if (found.onScreen && hasText) found.text = textFactsOf(element);
  }

  for (const root of roots) {
    root.adoptedStyleSheets = root.adoptedStyleSheets.filter((sheet) => sheet !== helper);
  }
  window.scrollTo({ top: 0, behavior: 'instant' });

  const root = document.documentElement;
  // One long text travels from the browser to Python much faster than thousands of objects.
  return JSON.stringify({
    title: clip(document.title, 300),
    lang: root.getAttribute('lang')?.toWellFormed() ?? null,
    rootHtml: snippetOf(root).replace(/>.*/s, '>'),
    viewports: [...document.querySelectorAll('meta[name="viewport" i]')].map((meta) => ({
      content: clip(meta.content, 300),
      html: snippetOf(meta),
      selector: 'meta[name="viewport"]',
    })),
    elements: facts.map((item) => item.facts).filter(Boolean),
  });
};
