import { DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { switchMap } from 'rxjs';

import { Announcer } from '../../core/announcer';
import { errorMessage } from '../../core/api-error';
import { LOADING, toLoadState } from '../../core/load-state';
import { ScanStatus } from '../../core/models';
import { PageTitle } from '../../core/page-title';
import { ScansApi } from '../../core/scans-api';
import { DeleteScanDialog } from '../../shared/delete-scan-dialog';
import { ErrorMessage } from '../../shared/error-message';
import { LoadingMessage } from '../../shared/loading-message';
import { WebLink } from '../../shared/web-link';
import { ReportSummary } from './report-summary';
import { ScanProgress } from './scan-progress';

const SPOKEN_STATUS: Record<ScanStatus, string> = {
  queued: 'Your check is waiting in line.',
  running: 'The page is being checked.',
  done: 'The report is ready.',
  failed: 'The check failed.',
};

/** One scan, from waiting in line to the finished report. */
@Component({
  selector: 'app-report-page',
  imports: [
    DatePipe,
    RouterLink,
    ReportSummary,
    ScanProgress,
    DeleteScanDialog,
    ErrorMessage,
    LoadingMessage,
    WebLink,
  ],
  templateUrl: './report-page.html',
  styleUrl: './report-page.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ReportPage {
  private readonly api = inject(ScansApi);
  private readonly router = inject(Router);

  /** From the address: /scans/:id */
  readonly id = input.required<string>();

  private readonly attempt = signal(1);
  private readonly request = computed(() => ({ id: this.id(), attempt: this.attempt() }));

  // switchMap drops the old scan when the id changes, and toSignal unsubscribes
  // when the user leaves the page. Both stop the polling.
  protected readonly state = toSignal(
    toObservable(this.request).pipe(switchMap(({ id }) => this.api.watch(id).pipe(toLoadState()))),
    { initialValue: LOADING },
  );

  protected readonly scan = computed(() => {
    const state = this.state();
    return state.status === 'ready' ? state.value : null;
  });

  protected readonly starting = signal(false);
  protected readonly startError = signal<string | null>(null);

  constructor() {
    const announcer = inject(Announcer);
    const pageTitle = inject(PageTitle);

    // Computed values only change when the text does, so an unchanged status is
    // not read out again after every poll.
    const host = computed(() => this.scan()?.host);
    const status = computed(() => this.scan()?.status);
    effect(() => {
      if (host()) pageTitle.set(`Report for ${host()}`);
    });
    effect(() => {
      const current = status();
      if (current) announcer.say(SPOKEN_STATUS[current]);
    });
  }

  protected retry(): void {
    this.attempt.update((attempt) => attempt + 1);
  }

  protected checkAgain(url: string): void {
    if (this.starting()) {
      return;
    }
    this.starting.set(true);
    this.startError.set(null);
    this.api.create(url).subscribe({
      next: (scan) => {
        this.starting.set(false);
        void this.router.navigate(['/scans', scan.id]);
      },
      error: (error: unknown) => {
        this.starting.set(false);
        this.startError.set(errorMessage(error));
      },
    });
  }

  protected leave(): void {
    void this.router.navigate(['/history']);
  }
}
