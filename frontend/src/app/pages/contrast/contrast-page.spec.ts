import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router, withComponentInputBinding } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { apiErrorInterceptor } from '../../core/api-error';
import { ContrastPage } from './contrast-page';
import { toHexColor } from './hex-color';

describe('toHexColor', () => {
  it.each([
    ['#1A2B3C', '#1a2b3c'],
    ['1a2b3c', '#1a2b3c'],
    [' #abc ', '#aabbcc'],
  ])('reads %s', (text, color) => {
    expect(toHexColor(text)).toBe(color);
  });

  it.each(['', '#12', '#12345', 'red', '#12345g'])('refuses "%s"', (text) => {
    expect(toHexColor(text)).toBeNull();
  });
});

describe('ContrastPage', () => {
  async function open(url: string) {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'contrast', component: ContrastPage }], withComponentInputBinding()),
        provideHttpClient(withInterceptors([apiErrorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    const harness = await RouterTestingHarness.create(url);
    const page = harness.routeNativeElement!;
    document.body.append(harness.fixture.nativeElement as HTMLElement);
    const http = TestBed.inject(HttpTestingController);

    return {
      page,
      field: (id: string) => page.querySelector<HTMLInputElement>('#' + id)!,
      url: () => TestBed.inject(Router).url,
      type: async (id: string, text: string) => {
        const field = page.querySelector<HTMLInputElement>('#' + id)!;
        field.value = text;
        field.dispatchEvent(new Event('input'));
        await harness.fixture.whenStable();
      },
      answer: async (foreground: string, background: string, suggestedForeground?: string) => {
        // Waits for the short pause that collects quick changes.
        const request = await vi.waitFor(() =>
          http.expectOne(
            ({ params }) =>
              params.get('foreground') === foreground && params.get('background') === background,
          ),
        );
        const passes = { aaNormal: false, aaLarge: true, aaaNormal: false, aaaLarge: false };
        request.flush({ ratio: 3.54, passes, suggestedForeground: suggestedForeground ?? null });
        await harness.fixture.whenStable();
      },
      press: async (text: string) => {
        [...page.querySelectorAll('button')].find((b) => b.textContent.includes(text))!.click();
        await harness.fixture.whenStable();
      },
    };
  }

  it('reads both colours from the address', async () => {
    const tool = await open('/contrast?foreground=%23888888&background=%23ffffff');
    expect(tool.field('foreground').value).toBe('#888888');
    await tool.answer('#888888', '#ffffff');
    expect(tool.page.textContent).toContain('3.54');
  });

  it('uses the default when the address holds no real colour', async () => {
    const tool = await open('/contrast?foreground=javascript:alert(1)');
    expect(tool.field('foreground').value).toBe('#767676');
  });

  it('writes a new colour to the address, but not a half typed one', async () => {
    const tool = await open('/contrast');
    await tool.type('foreground', '#12');
    expect(tool.url()).toBe('/contrast');
    expect(tool.field('foreground').getAttribute('aria-invalid')).toBe('true');

    await tool.type('foreground', '#123456');
    expect(tool.url()).toBe('/contrast?foreground=%23123456&background=%23ffffff');
    await tool.answer('#123456', '#ffffff');
  });

  it('applies the suggestion with one press', async () => {
    const tool = await open('/contrast?foreground=%23888888');
    await tool.answer('#888888', '#ffffff', '#767676');
    await tool.press('Use #767676');
    expect(tool.url()).toContain('foreground=%23767676');
    expect(tool.field('foreground').value).toBe('#767676');
    // The button is gone, so keyboard focus needs a new place.
    expect(document.activeElement).toBe(tool.field('foreground'));
  });
});
