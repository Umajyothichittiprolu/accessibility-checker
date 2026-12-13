import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/**
 * Text in a pair of colours. It is drawn as a picture, because it shows the
 * colours of another page and may be hard to read on purpose.
 */
@Component({
  selector: 'app-contrast-sample',
  template: `
    <svg role="img" [attr.aria-label]="'Sample: ' + foreground() + ' on ' + background()">
      <rect width="100%" height="100%" [attr.fill]="background()" />
      <text x="12" y="50%" dominant-baseline="central" [attr.fill]="foreground()">
        {{ text() }}
      </text>
    </svg>
  `,
  styles: `
    :host {
      display: block;
      height: 3.25rem;
      font-size: 1.0625rem;
    }

    svg {
      display: block;
      width: 100%;
      height: 100%;
      border: 1px solid var(--ac-control);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ContrastSample {
  readonly foreground = input.required<string>();
  readonly background = input.required<string>();
  readonly text = input('Sample text');
}
