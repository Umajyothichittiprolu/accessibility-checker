import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';

import { Scan } from '../../core/models';
import { scoreMeaning } from '../../shared/score-meaning';
import { SEVERITIES, SEVERITY_LABELS, SEVERITY_MEANINGS } from '../../shared/severity';
import { SeverityMarker } from '../../shared/severity-marker';
import { scoreChange } from './score-change';
import { TrendChart } from './trend-chart';

/** The top of a report: score, change since last time and counts by severity. */
@Component({
  selector: 'app-report-summary',
  imports: [DatePipe, RouterLink, SeverityMarker, TrendChart],
  templateUrl: './report-summary.html',
  styleUrl: './report-summary.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ReportSummary {
  readonly scan = input.required<Scan>();

  protected readonly severities = SEVERITIES;
  protected readonly labels = SEVERITY_LABELS;
  protected readonly severityMeanings = SEVERITY_MEANINGS;

  protected readonly score = computed(() => this.scan().score ?? 0);
  protected readonly meaning = computed(() => scoreMeaning(this.score()));
  protected readonly change = computed(() => {
    const previous = this.scan().previous;
    return previous && scoreChange(this.score(), previous.score);
  });
}
