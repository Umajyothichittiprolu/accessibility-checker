import { ChangeDetectionStrategy, Component, input } from '@angular/core';

@Component({
  selector: 'app-loading-message',
  template: `
    <p role="status">{{ text() }}</p>
    <div class="bar" aria-hidden="true"></div>
  `,
  styles: `
    :host {
      display: block;
      max-width: 24rem;
      padding-block: 1.5rem;
    }

    p {
      margin-bottom: 0.5rem;
    }

    .bar {
      height: 6px;
      background: linear-gradient(var(--ac-ink), var(--ac-ink)) 0 0 / 30% 100% no-repeat
        var(--ac-board);
      animation: slide 1.4s ease-in-out infinite alternate;
    }

    @keyframes slide {
      to {
        background-position: 100% 0;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LoadingMessage {
  readonly text = input('Loading…');
}
