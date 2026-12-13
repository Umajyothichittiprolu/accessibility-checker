import { afterNextRender, DOCUMENT, inject, Injector } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router } from '@angular/router';
import { filter, map, pairwise, startWith } from 'rxjs';

/**
 * In a single-page app the browser does not notice a page change, so keyboard
 * and screen-reader users would stay where the old link was. This moves focus
 * to the new page's h1. Call it once, from the app shell.
 */
export function focusHeadingAfterNavigation(): void {
  const document = inject(DOCUMENT);
  const injector = inject(Injector);

  inject(Router)
    .events.pipe(
      filter((event) => event instanceof NavigationEnd),
      // A new search or colour only changes the part after "?": not a new page.
      map((event) => event.urlAfterRedirects.split(/[?#]/)[0]),
      startWith(null),
      pairwise(),
      // The browser handles the very first page itself.
      filter(([previous, current]) => previous !== null && previous !== current),
      takeUntilDestroyed(),
    )
    .subscribe(() => {
      afterNextRender(
        () => {
          const heading = document.querySelector('h1');
          if (heading) {
            heading.tabIndex = -1; // makes it focusable from code only
            heading.focus({ preventScroll: true });
          }
        },
        { injector },
      );
    });
}
