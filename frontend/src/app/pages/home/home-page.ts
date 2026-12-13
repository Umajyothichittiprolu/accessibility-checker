import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { switchMap } from 'rxjs';

import { LOADING, toLoadState } from '../../core/load-state';
import { ScanSummary } from '../../core/models';
import { ScansApi } from '../../core/scans-api';
import { EmptyMessage } from '../../shared/empty-message';
import { ErrorMessage } from '../../shared/error-message';
import { LoadingMessage } from '../../shared/loading-message';
import { ScanForm } from '../../shared/scan-form';
import { ScanList } from '../../shared/scan-list';

const RECENT = 5;

@Component({
  selector: 'app-home-page',
  imports: [RouterLink, ScanForm, ScanList, LoadingMessage, ErrorMessage, EmptyMessage],
  templateUrl: './home-page.html',
  styleUrl: './home-page.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HomePage {
  private readonly api = inject(ScansApi);
  private readonly router = inject(Router);

  /** Counting up starts a new request. */
  private readonly attempt = signal(1);

  protected readonly recent = toSignal(
    toObservable(this.attempt).pipe(
      switchMap(() => this.api.list({ page: 1, pageSize: RECENT, search: '' }).pipe(toLoadState())),
    ),
    { initialValue: LOADING },
  );

  protected openReport(scan: ScanSummary): void {
    void this.router.navigate(['/scans', scan.id]);
  }

  protected retry(): void {
    this.attempt.update((attempt) => attempt + 1);
  }
}
