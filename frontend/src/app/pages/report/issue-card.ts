import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';

import { Icon } from '../../shared/icon';
import { RuleExplanation } from '../../shared/rule-explanation';
import { SEVERITY_LABELS } from '../../shared/severity';
import { SeverityMarker } from '../../shared/severity-marker';
import { ElementDetails } from './element-details';
import { NumberedIssue } from './findings';
import { ReportState } from './report-state';

const SHOWN_AT_FIRST = 5;

/** One kind of problem: a heading that opens the explanation and the elements. */
@Component({
  selector: 'app-issue-card',
  imports: [Icon, RuleExplanation, SeverityMarker, ElementDetails],
  templateUrl: './issue-card.html',
  styleUrl: './issue-card.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class IssueCard {
  protected readonly state = inject(ReportState);

  readonly numbered = input.required<NumberedIssue>();

  protected readonly labels = SEVERITY_LABELS;
  protected readonly issue = computed(() => this.numbered().issue);
  protected readonly isOpen = computed(() => this.state.openRules().has(this.issue().ruleId));

  private readonly showAll = signal(false);
  protected readonly findings = computed(() => {
    const { findings } = this.numbered();
    const firstOnes = findings.slice(0, SHOWN_AT_FIRST);
    // A finding picked on the screenshot must be visible here as well.
    const selected = this.state.selectedFinding();
    const selectedIsFurtherDown =
      selected !== null && findings.includes(selected) && !firstOnes.includes(selected);
    return this.showAll() || selectedIsFurtherDown ? findings : firstOnes;
  });
  protected readonly hiddenCount = computed(
    () => this.numbered().findings.length - this.findings().length,
  );

  /** "1 to 4", the numbers to look for on the screenshot. */
  protected readonly numberRange = computed(() => {
    const { findings } = this.numbered();
    const first = findings[0]?.number;
    const last = findings.at(-1)?.number;
    return first === last ? `number ${first}` : `numbers ${first} to ${last}`;
  });

  protected toggle(): void {
    this.state.toggleRule(this.issue().ruleId);
  }

  protected showMore(): void {
    const firstNew = this.numbered().findings[this.findings().length];
    this.showAll.set(true);
    // The button goes away now, so give the keyboard focus a new place.
    this.state.focusInList(firstNew.number);
  }
}
