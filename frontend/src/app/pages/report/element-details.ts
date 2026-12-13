import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

import { AffectedElement } from '../../core/models';
import { ContrastSample } from '../../shared/contrast-sample';

/**
 * What is wrong with one element, and its code.
 * The code comes from a page we do not trust, so it is only ever shown as text.
 */
@Component({
  selector: 'app-element-details',
  imports: [DecimalPipe, RouterLink, ContrastSample],
  templateUrl: './element-details.html',
  styleUrl: './element-details.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ElementDetails {
  readonly element = input.required<AffectedElement>();
}
