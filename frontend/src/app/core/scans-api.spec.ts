import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { ApiError, apiErrorInterceptor } from './api-error';
import { Scan } from './models';
import { ScansApi } from './scans-api';

// One poll, plus a moment for the restarted timer after a failure.
const NEXT_POLL = 1501;

describe('ScansApi.watch', () => {
  let api: ScansApi;
  let http: HttpTestingController;

  beforeEach(() => {
    vi.useFakeTimers();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([apiErrorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    api = TestBed.inject(ScansApi);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    vi.useRealTimers();
  });

  const answer = (status: Scan['status']) => {
    http.expectOne('/api/scans/42').flush({ id: '42', status });
  };

  it('asks at once, then every 1.5 seconds, and stops when the scan is done', () => {
    const seen: string[] = [];
    let completed = false;
    api.watch('42').subscribe({
      next: (scan) => seen.push(scan.status),
      complete: () => (completed = true),
    });

    vi.advanceTimersByTime(0);
    answer('queued');
    vi.advanceTimersByTime(1499);
    http.expectNone('/api/scans/42');
    vi.advanceTimersByTime(1);
    answer('running');
    vi.advanceTimersByTime(1500);
    answer('done');

    vi.advanceTimersByTime(10_000);
    http.expectNone('/api/scans/42');
    expect(seen).toEqual(['queued', 'running', 'done']);
    expect(completed).toBe(true);
  });

  it('stops when the user leaves the page', () => {
    const subscription = api.watch('42').subscribe();
    vi.advanceTimersByTime(0);
    answer('running');

    subscription.unsubscribe();

    vi.advanceTimersByTime(10_000);
    http.expectNone('/api/scans/42');
  });

  it('does not send a second request while one is still running', () => {
    api.watch('42').subscribe();
    vi.advanceTimersByTime(6000);
    answer('done');
  });

  it('survives a short hiccup', () => {
    const seen: string[] = [];
    api.watch('42').subscribe((scan) => seen.push(scan.status));
    vi.advanceTimersByTime(0);
    http.expectOne('/api/scans/42').error(new ProgressEvent('error'));
    vi.advanceTimersByTime(NEXT_POLL);
    answer('done');
    expect(seen).toEqual(['done']);
  });

  it('gives up after three failures in a row', () => {
    let error: unknown;
    api.watch('42').subscribe({ error: (e: unknown) => (error = e) });
    for (let i = 0; i < 3; i++) {
      vi.advanceTimersByTime(i === 0 ? 0 : NEXT_POLL);
      http
        .expectOne('/api/scans/42')
        .flush(null, { status: 503, statusText: 'Service Unavailable' });
    }
    vi.advanceTimersByTime(10_000);
    expect(error).toBeInstanceOf(ApiError);
  });

  it('gives up at once when the scan does not exist', () => {
    let error: unknown;
    api.watch('42').subscribe({ error: (e: unknown) => (error = e) });
    vi.advanceTimersByTime(0);
    http
      .expectOne('/api/scans/42')
      .flush({ detail: 'This report does not exist.' }, { status: 404, statusText: 'Not Found' });
    vi.advanceTimersByTime(10_000);
    expect((error as ApiError).message).toBe('This report does not exist.');
  });
});
