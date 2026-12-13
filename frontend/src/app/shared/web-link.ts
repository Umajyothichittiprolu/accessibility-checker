import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { isWebAddress } from '../core/web-address';
import { Icon } from './icon';

/**
 * Shows an address that came from a scan. It becomes a link only if it is a
 * normal web address, otherwise it stays plain text.
 */
@Component({
  selector: 'app-web-link',
  imports: [Icon],
  template: `
    @if (isSafe()) {
      <a [href]="url()" target="_blank" rel="noopener noreferrer"
        >{{ label() ?? url() }} <app-icon name="external" /><span class="visually-hidden">
          (opens in a new tab)</span
        ></a
      >
    } @else {
      {{ label() ?? url() }}
    }
  `,
  styles: `
    :host {
      overflow-wrap: anywhere;
    }

    app-icon {
      font-size: 0.8em;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class WebLink {
  readonly url = input.required<string>();
  readonly label = input<string>();
  protected readonly isSafe = computed(() => isWebAddress(this.url()));
}
