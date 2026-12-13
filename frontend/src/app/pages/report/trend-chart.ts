import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { switchMap } from 'rxjs';

import { LOADING, toLoadState } from '../../core/load-state';
import { ScansApi } from '../../core/scans-api';
import { ErrorMessage } from '../../shared/error-message';
import { LoadingMessage } from '../../shared/loading-message';
import { trendDots } from './trend-dots';

/** Scores of earlier checks of the same page, as a line and as a table. */
@Component({
  selector: 'app-trend-chart',
  imports: [DatePipe, RouterLink, ErrorMessage, LoadingMessage],
  templateUrl: './trend-chart.html',
  styleUrl: './trend-chart.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TrendChart {
  private readonly api = inject(ScansApi);

  readonly scanId = input.required<string>();

  private readonly attempt = signal(1);
  private readonly request = computed(() => ({ id: this.scanId(), attempt: this.attempt() }));

  protected readonly state = toSignal(
    toObservable(this.request).pipe(switchMap(({ id }) => this.api.trend(id).pipe(toLoadState()))),
    { initialValue: LOADING },
  );

  protected readonly dots = computed(() => {
    const state = this.state();
    return state.status === 'ready' ? trendDots(state.value) : [];
  });

  protected retry(): void {
    this.attempt.update((attempt) => attempt + 1);
  }
}
