import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { Rule } from '../core/models';
import { Icon } from './icon';
import { WebLink } from './web-link';

/** A rule in plain words. Used in reports and on the "What we check" page. */
@Component({
  selector: 'app-rule-explanation',
  imports: [Icon, WebLink],
  templateUrl: './rule-explanation.html',
  styleUrl: './rule-explanation.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RuleExplanation {
  readonly rule = input.required<Rule>();
}
