import { ChangeDetectionStrategy, Component, effect, inject, input } from '@angular/core';

import { Scan } from '../../core/models';
import { Icon } from '../../shared/icon';
import { ElementDetails } from './element-details';
import { IssueList } from './issue-list';
import { ReportState } from './report-state';
import { ReportSummary } from './report-summary';
import { ScreenshotBoard } from './screenshot-board';
import { SeverityFilter } from './severity-filter';

/** A finished report. */
@Component({
  selector: 'app-report-view',
  imports: [Icon, ElementDetails, IssueList, ReportSummary, ScreenshotBoard, SeverityFilter],
  providers: [ReportState],
  templateUrl: './report-view.html',
  styleUrl: './report-view.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ReportView {
  protected readonly state = inject(ReportState);

  readonly scan = input.required<Scan>();

  constructor() {
    effect(() => {
      this.state.scan.set(this.scan());
    });
  }
}
