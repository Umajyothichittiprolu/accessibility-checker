import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { exhaustMap, Observable, retry, takeWhile, throwError, timer } from 'rxjs';

import { ApiError } from './api-error';
import { Scan, ScanPage, ScanSummary, TrendPoint } from './models';

const POLL_EVERY_MS = 1500;
const FAILED_POLLS_IN_A_ROW = 3;

@Injectable({ providedIn: 'root' })
export class ScansApi {
  private readonly http = inject(HttpClient);

  create(url: string): Observable<ScanSummary> {
    return this.http.post<ScanSummary>('/api/scans', { url });
  }

  list(options: { page: number; pageSize: number; search: string }): Observable<ScanPage> {
    return this.http.get<ScanPage>('/api/scans', { params: options });
  }

  get(id: string): Observable<Scan> {
    return this.http.get<Scan>(`/api/scans/${encodeURIComponent(id)}`);
  }

  delete(id: string): Observable<unknown> {
    return this.http.delete(`/api/scans/${encodeURIComponent(id)}`);
  }

  trend(id: string): Observable<TrendPoint[]> {
    return this.http.get<TrendPoint[]>(`/api/scans/${encodeURIComponent(id)}/trend`);
  }

  /**
   * Asks for a scan again and again until it is done or failed.
   * Polling also stops as soon as the caller unsubscribes.
   */
  watch(id: string): Observable<Scan> {
    return timer(0, POLL_EVERY_MS).pipe(
      // exhaustMap skips a tick while the previous request is still running.
      exhaustMap(() => this.get(id)),
      retry({
        count: FAILED_POLLS_IN_A_ROW - 1,
        resetOnSuccess: true,
        delay: (error: unknown) =>
          isWorthRetrying(error) ? timer(POLL_EVERY_MS) : throwError(() => error),
      }),
      // `true` also passes on the last value: the finished scan.
      takeWhile((scan) => scan.status === 'queued' || scan.status === 'running', true),
    );
  }
}

/** A short hiccup may pass. A 4xx answer, such as "not found", will not. */
function isWorthRetrying(error: unknown): boolean {
  return !(error instanceof ApiError) || error.status === 0 || error.status >= 500;
}
