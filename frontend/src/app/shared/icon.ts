import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

const PATHS = {
  check: 'm3 8.5 3.5 3.5L13 4.5',
  cross: 'm4 4 8 8m0-8-8 8',
  arrow: 'M2 8h11M8.5 3.5 13 8l-4.5 4.5',
  external: 'M6 3H3v10h10v-3M9 2.5h4.5V7M13 3 7.5 8.5',
  chevron: 'm3.5 6 4.5 4.5L12.5 6',
};

/** A small line icon. Always decoration: the words next to it carry the meaning. */
@Component({
  selector: 'app-icon',
  template: `
    <svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">
      <path [attr.d]="path()" />
    </svg>
  `,
  styles: `
    :host {
      display: inline-block;
      flex: none;
      width: 1em;
      height: 1em;
      vertical-align: -0.125em;
    }

    svg {
      display: block;
      fill: none;
      stroke: currentColor;
      stroke-width: 2;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Icon {
  readonly name = input.required<keyof typeof PATHS>();
  protected readonly path = computed(() => PATHS[this.name()]);
}
