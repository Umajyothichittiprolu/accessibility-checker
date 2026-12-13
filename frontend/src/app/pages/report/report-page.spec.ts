import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { Announcer } from '../../core/announcer';
import { apiErrorInterceptor } from '../../core/api-error';
import { ReportPage } from './report-page';

describe('ReportPage', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([apiErrorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
  });

  afterEach(() => vi.useRealTimers());

  function open() {
    const fixture = TestBed.createComponent(ReportPage);
    fixture.componentRef.setInput('id', '42');
    fixture.detectChanges();
    const http = TestBed.inject(HttpTestingController);
    return {
      fixture,
      http,
      page: fixture.nativeElement as HTMLElement,
      spoken: TestBed.inject(Announcer).message,
      answer: (scan: object) => {
        vi.advanceTimersByTime(1500);
        http.expectOne('/api/scans/42').flush({ id: '42', host: 'example.com', ...scan });
        fixture.detectChanges();
      },
    };
  }

  it('tells in words what happens while the report is not ready', () => {
    const { page, spoken, answer } = open();
    answer({ status: 'queued' });
    expect(page.querySelector('.current')?.textContent).toContain('Waiting in line');
    expect(spoken()).toBe('Your check is waiting in line.');
    answer({ status: 'running' });
    expect(page.querySelector('.current')?.textContent).toContain('checking the page');
    expect(spoken()).toBe('The page is being checked.');
  });

  it('shows the reason when the check fails, and asks no more', () => {
    const { page, http, answer } = open();
    answer({ status: 'failed', error: 'The page took too long.' });
    expect(page.querySelector('app-error-message')?.textContent).toContain(
      'The page took too long.',
    );
    vi.advanceTimersByTime(10_000);
    http.verify();
  });

  it('stops asking when the user leaves the page', () => {
    const { fixture, http, answer } = open();
    answer({ status: 'running' });
    fixture.destroy();
    vi.advanceTimersByTime(10_000);
    http.verify();
  });
});
