import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { apiErrorInterceptor } from '../core/api-error';
import { ScanSummary } from '../core/models';
import { ScanForm } from './scan-form';

describe('ScanForm', () => {
  async function render() {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([apiErrorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    const fixture = TestBed.createComponent(ScanForm);
    const page = fixture.nativeElement as HTMLElement;
    document.body.append(page); // focus only works inside the document
    await fixture.whenStable();

    const field = page.querySelector('input')!;
    const started: ScanSummary[] = [];
    fixture.componentInstance.started.subscribe((scan) => started.push(scan));

    return {
      field,
      started,
      http: TestBed.inject(HttpTestingController),
      error: () => page.querySelector('[role=alert]')?.textContent,
      send: async (address: string) => {
        field.value = address;
        field.dispatchEvent(new Event('input'));
        page.querySelector('button')?.click();
        await fixture.whenStable();
      },
      stable: () => fixture.whenStable(),
    };
  }

  it.each([
    ['', 'Enter the address'],
    ['   ', 'Enter the address'],
    ['ftp://example.com', 'not a web address'],
    ['two words', 'not a web address'],
    ['example.com/' + 'a'.repeat(2048), 'too long'],
  ])('refuses "%s" without asking the server', async (address, message) => {
    const form = await render();
    await form.send(address);

    form.http.expectNone('/api/scans');
    expect(form.error()).toContain(message);
    expect(form.field.getAttribute('aria-invalid')).toBe('true');
    expect(document.activeElement).toBe(form.field);
  });

  it('sends an address without a scheme and reports the started scan', async () => {
    const form = await render();
    await form.send(' example.com ');

    const request = form.http.expectOne('/api/scans');
    expect(request.request.body).toEqual({ url: 'example.com' });
    request.flush({ id: '42' });
    expect(form.started.map((scan) => scan.id)).toEqual(['42']);
  });

  it('shows the reason when the server refuses, and can send again', async () => {
    const form = await render();
    await form.send('192.168.0.1');
    form.http
      .expectOne('/api/scans')
      .flush({ detail: 'This address is private.' }, { status: 422, statusText: 'Unprocessable' });
    await form.stable();

    expect(form.error()).toBe('This address is private.');
    expect(document.activeElement).toBe(form.field);

    await form.send('example.com');
    expect(form.error()).toBe('');
    form.http.expectOne('/api/scans');
  });
});
