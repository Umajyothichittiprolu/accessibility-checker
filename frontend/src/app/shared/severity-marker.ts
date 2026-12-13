import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { Severity } from '../core/models';

/**
 * The numbered tag that marks a finding, used in lists and on screenshots.
 * Colour alone never tells the severity: the shape does too, and the text next
 * to a marker names it in words.
 */
@Component({
  selector: 'app-severity-marker',
  template: `<ng-content />`,
  styleUrl: './severity-marker.scss',
  host: { '[class]': 'severity()' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SeverityMarker {
  readonly severity = input.required<Severity>();
}
