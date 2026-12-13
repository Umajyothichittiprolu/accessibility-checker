import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';

import { ScanStatus, ScanSummary } from '../core/models';
import { SEVERITIES, SEVERITY_LABELS } from './severity';
import { SeverityMarker } from './severity-marker';

/** Rows of scans, used for recent checks and for the history. */
@Component({
  selector: 'app-scan-list',
  imports: [DatePipe, RouterLink, SeverityMarker],
  templateUrl: './scan-list.html',
  styleUrl: './scan-list.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ScanList {
  readonly scans = input.required<ScanSummary[]>();
  readonly canDelete = input(false);
  readonly deleteClicked = output<ScanSummary>();

  protected readonly severities = SEVERITIES;
  protected readonly labels = SEVERITY_LABELS;
  protected readonly statusWords: Record<ScanStatus, string> = {
    queued: 'Waiting',
    running: 'Checking',
    done: 'Done',
    failed: 'Failed',
  };
}
