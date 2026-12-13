import {
  afterRenderEffect,
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  inject,
} from '@angular/core';

import { IssueCard } from './issue-card';
import { ReportState } from './report-state';

/** All problems that pass the filter, grouped by rule. */
@Component({
  selector: 'app-issue-list',
  imports: [IssueCard],
  template: `
    @for (numbered of state.visibleIssues(); track numbered.issue.ruleId) {
      <app-issue-card [numbered]="numbered" />
    }
  `,
  styles: `
    :host {
      display: block;
      border-top: 2px solid var(--ac-ink);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class IssueList {
  protected readonly state = inject(ReportState);

  constructor() {
    const document = inject(DOCUMENT);
    // Runs after rendering, so the finding exists even if its card was closed.
    afterRenderEffect(() => {
      const request = this.state.focusRequest();
      if (request?.place === 'list') {
        document.getElementById(`finding-${request.number}`)?.focus();
      }
    });
  }
}
