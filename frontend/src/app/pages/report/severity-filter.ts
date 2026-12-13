import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';

import { Announcer } from '../../core/announcer';
import { Severity } from '../../core/models';
import { SEVERITIES, SEVERITY_LABELS } from '../../shared/severity';
import { SeverityMarker } from '../../shared/severity-marker';
import { ReportState } from './report-state';

/** Buttons that limit the list and the markers to one severity. */
@Component({
  selector: 'app-severity-filter',
  imports: [SeverityMarker],
  template: `
    <div class="buttons" role="group" aria-label="Filter by severity">
      <button
        type="button"
        class="btn btn-outline-primary"
        [attr.aria-pressed]="state.severity() === null"
        (click)="filterBy(null)"
      >
        All
      </button>
      @for (severity of severities(); track severity) {
        <button
          type="button"
          class="btn btn-outline-primary"
          [attr.aria-pressed]="state.severity() === severity"
          (click)="filterBy(severity)"
        >
          <app-severity-marker [severity]="severity" />
          {{ labels[severity] }}
        </button>
      }
    </div>
  `,
  styles: `
    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }

    .btn {
      display: inline-flex;
      gap: 0.5rem;
      align-items: center;
    }

    [aria-pressed='true'] {
      --bs-btn-bg: var(--ac-highlighter);

      box-shadow: inset 0 -4px var(--ac-ink);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SeverityFilter {
  protected readonly state = inject(ReportState);
  private readonly announcer = inject(Announcer);

  protected readonly labels = SEVERITY_LABELS;
  /** Only severities that this report contains. */
  protected readonly severities = computed(() =>
    SEVERITIES.filter((severity) =>
      this.state.scan()?.issues.some((issue) => issue.severity === severity),
    ),
  );

  protected filterBy(severity: Severity | null): void {
    this.state.filterBy(severity);
    const kinds = this.state.visibleIssues().length;
    this.announcer.say(`${kinds} ${kinds === 1 ? 'kind' : 'kinds'} of problems shown.`);
  }
}
