import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** What is happening while the report is not ready yet. */
@Component({
  selector: 'app-scan-progress',
  template: `
    <div class="crop">
      <div class="sheet">
        <ol>
          <li [class.current]="status() === 'queued'">
            Waiting in line
            <span>{{
              status() === 'queued' ? 'Now. One page is checked at a time.' : 'Done'
            }}</span>
          </li>
          <li [class.current]="status() === 'running'">
            Opening and checking the page
            <span>{{
              status() === 'running'
                ? 'Now. Most pages take a few seconds, slow ones up to a minute.'
                : 'Next'
            }}</span>
          </li>
          <li>
            Your report
            <span>Opens here by itself</span>
          </li>
        </ol>
        <div class="scanner" aria-hidden="true"></div>
      </div>
    </div>
  `,
  styleUrl: './scan-progress.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ScanProgress {
  readonly status = input.required<'queued' | 'running'>();
}
