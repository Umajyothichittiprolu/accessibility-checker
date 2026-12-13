import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-site-footer',
  imports: [RouterLink],
  template: `
    <footer>
      <div class="container-xl">
        <p>
          Automatic checks find only part of all problems. A page still needs a person who tries it
          with a keyboard and a screen reader.
          <a routerLink="/rules">See what we check</a>
        </p>
      </div>
    </footer>
  `,
  styles: `
    footer {
      padding-block: 1.5rem;
      border-top: 2px solid var(--ac-ink);
    }

    p {
      margin: 0;
      color: var(--ac-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SiteFooter {}
