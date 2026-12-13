import { TestBed } from '@angular/core/testing';

import { WebLink } from './web-link';

describe('WebLink', () => {
  async function render(url: string) {
    const fixture = TestBed.createComponent(WebLink);
    fixture.componentRef.setInput('url', url);
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  }

  it('links to http and https addresses', async () => {
    const link = (await render('https://example.com/')).querySelector('a');
    expect(link?.href).toBe('https://example.com/');
    expect(link?.rel).toContain('noopener');
  });

  it.each(['javascript:alert(1)', 'data:text/html,hello', 'file:///c:/secret', 'not an address'])(
    'shows %s as plain text',
    async (url) => {
      const element = await render(url);
      expect(element.querySelector('a')).toBeNull();
      expect(element.textContent).toContain(url);
    },
  );
});
