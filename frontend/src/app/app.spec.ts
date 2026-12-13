import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';

import { App } from './app';

@Component({ selector: 'app-first', template: '<h1>First</h1>' })
class First {}

@Component({ selector: 'app-second', template: '<h1>Second</h1>' })
class Second {}

describe('App', () => {
  async function start() {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: '', component: First },
          { path: 'second', component: Second },
        ]),
      ],
    });
    const fixture = TestBed.createComponent(App);
    const page = fixture.nativeElement as HTMLElement;
    document.body.append(page);
    const go = async (url: string) => {
      await TestBed.inject(Router).navigateByUrl(url);
      await fixture.whenStable();
    };
    await go('/');
    return { fixture, page, go };
  }

  it('leaves focus alone on the first page and moves it to the heading after that', async () => {
    const { go } = await start();
    expect(document.activeElement).toBe(document.body);

    await go('/second');
    expect(document.activeElement?.textContent).toBe('Second');
  });

  it('keeps focus when only the part after "?" changes', async () => {
    const { page, go } = await start();
    const link = page.querySelector<HTMLElement>('nav a');
    link?.focus();

    await go('/?search=shop');
    expect(document.activeElement).toBe(link);
  });

  it('moves focus to the main area with the skip link', async () => {
    const { page } = await start();
    page.querySelector<HTMLElement>('.skip-link')?.click();
    expect(document.activeElement).toBe(page.querySelector('main'));
  });
});
