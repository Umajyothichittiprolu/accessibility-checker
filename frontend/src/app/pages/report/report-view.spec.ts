import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AffectedElement, Box, Issue, Scan, Severity } from '../../core/models';
import { ReportView } from './report-view';

const SHEET = { width: 1000, height: 4000 };

// jsdom, the browser stand-in used by the tests, has no layout. This pretends
// that the screenshot is drawn in its actual size.
vi.stubGlobal(
  'ResizeObserver',
  class {
    constructor(private readonly callback: (entries: object[]) => void) {}
    observe() {
      this.callback([{ contentRect: SHEET }]);
    }
    disconnect() {
      // Nothing to clean up.
    }
  },
);
HTMLElement.prototype.scrollTo = () => undefined;

const at = (x: number, y: number): Box => ({ x, y, width: 50, height: 20 });

const element = (box: Box | null, html = '<img>'): AffectedElement => ({
  selector: 'img',
  html,
  message: 'This is wrong.',
  box,
  contrast: null,
});

const issue = (ruleId: string, severity: Severity, elements: AffectedElement[]) =>
  ({
    ruleId,
    title: ruleId,
    severity,
    wcag: [],
    total: elements.length,
    elements,
  }) as unknown as Issue;

const scan = {
  id: '1',
  host: 'example.com',
  score: 50,
  counts: { critical: 9, serious: 2, moderate: 0 },
  issues: [
    issue('image-alt', 'critical', [
      element(at(100, 100)),
      element(at(500, 100)),
      element(at(505, 105)), // covered by the one before
      ...[1, 2, 3, 4].map((row) => element(at(100, 100 + row * 100))),
      element(at(0, 9000)), // below the screenshot
      element(null),
    ]),
    issue('link-name', 'serious', [
      element(at(700, 700), '<img src=x onerror=alert(1)>'),
      element(null),
    ]),
  ],
  needsReview: [],
  passedRules: [],
  screenshot: { url: '/api/scans/1/screenshot', ...SHEET },
  previous: null,
} as unknown as Scan;

describe('ReportView', () => {
  async function render() {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(ReportView);
    const page = fixture.nativeElement as HTMLElement;
    document.body.append(page);
    fixture.componentRef.setInput('scan', scan);
    await fixture.whenStable();

    return {
      page,
      markers: () => [...page.querySelectorAll<HTMLButtonElement>('.marker')],
      markerNumbers: () =>
        [...page.querySelectorAll('.marker')].map((marker) => Number(marker.textContent)),
      press: async (text: string, within: ParentNode = page) => {
        [...within.querySelectorAll('button')].find((b) => b.textContent.includes(text))!.click();
        await fixture.whenStable();
      },
      click: async (target: HTMLElement) => {
        target.click();
        await fixture.whenStable();
      },
      key: async (key: string) => {
        document.activeElement!.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
        await fixture.whenStable();
      },
      panel: () => page.querySelector('app-finding-panel')!,
    };
  }

  it('marks what the screenshot shows and says how many are missing', async () => {
    const { page, markerNumbers } = await render();
    expect(markerNumbers()).toEqual([1, 2, 4, 5, 6, 7, 10]);
    expect(page.querySelector('.unmarked')?.textContent).toContain('3 more problems');
  });

  it('filters the list and the markers together and keeps the numbers', async () => {
    const { page, press, markerNumbers } = await render();
    await press('Serious');
    expect(page.querySelectorAll('app-issue-card').length).toBe(1);
    expect(markerNumbers()).toEqual([10]);

    await press('All');
    expect(page.querySelectorAll('app-issue-card').length).toBe(2);
  });

  it('forgets the selected marker when the filter hides it', async () => {
    const { markers, click, press, panel } = await render();
    await click(markers()[0]);
    expect(panel().textContent).toContain('image-alt');
    await press('Serious');
    expect(panel().textContent).toContain('Choose a number');
  });

  it('leads from a marker to its entry in the list, also behind "Show more"', async () => {
    const { page, markers, click, press, panel } = await render();
    expect(page.querySelector('#finding-7')).toBeNull();

    await click(markers()[5]);
    await press('How to fix it', panel());

    const entry = page.querySelector('#finding-7');
    expect(entry?.classList).toContain('selected');
    expect(document.activeElement).toBe(entry);
  });

  it('moves focus to the first new entry after "Show more"', async () => {
    const { page, press } = await render();
    await press('image-alt');
    await press('Show 4 more');
    expect(document.activeElement).toBe(page.querySelector('#finding-6'));
  });

  it('leads from the list to the marker', async () => {
    const { page, markers, press } = await render();
    await press('link-name');
    await press('on the', page.querySelector('#finding-10')!);

    const marker = markers().at(-1)!;
    expect(document.activeElement).toBe(marker);
    expect(marker.getAttribute('aria-pressed')).toBe('true');
  });

  it('offers no marker button for an element without a place', async () => {
    const { page, press } = await render();
    await press('link-name');
    const entry = page.querySelector('#finding-11')!;
    expect(entry.querySelector('button')).toBeNull();
    expect(entry.textContent).toContain('Not marked on the screenshot');
  });

  it('goes through a group of markers with repeated presses', async () => {
    const { markers, click, panel } = await render();
    const group = () => markers()[1];
    expect(group().getAttribute('aria-label')).toContain('and 1 more close by');

    await click(group());
    expect(panel().textContent).toContain('1 of 2');
    await click(group());
    expect(group().textContent.trim()).toBe('3');
    await click(group());
    expect(group().textContent.trim()).toBe('2');
  });

  it('is one Tab stop and moves between markers with the arrow keys', async () => {
    const { markers, key } = await render();
    const tabStops = () => markers().filter((marker) => marker.tabIndex === 0);
    expect(tabStops()).toEqual([markers()[0]]);

    tabStops()[0].focus();
    await key('ArrowRight');
    expect(document.activeElement).toBe(markers()[1]);
    expect(tabStops()).toEqual([markers()[1]]);
    await key('End');
    expect(document.activeElement).toBe(markers().at(-1));
    await key('ArrowDown');
    expect(document.activeElement).toBe(markers().at(-1));
    await key('Home');
    expect(document.activeElement).toBe(markers()[0]);
  });

  it('shows code from the scanned page as text, never as HTML', async () => {
    const { page, press } = await render();
    await press('link-name');
    expect(page.querySelector('#finding-10')?.textContent).toContain('onerror=alert(1)');
    expect(page.querySelector('#finding-10 img')).toBeNull();
  });
});
