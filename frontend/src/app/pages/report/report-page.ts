import { ChangeDetectionStrategy, Component } from '@angular/core';

@Component({
  selector: 'app-report-page',
  template: `<h1>Report</h1>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ReportPage {}
