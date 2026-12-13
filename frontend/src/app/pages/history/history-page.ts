import { ChangeDetectionStrategy, Component } from '@angular/core';

@Component({
  selector: 'app-history-page',
  template: `<h1>History</h1>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HistoryPage {}
