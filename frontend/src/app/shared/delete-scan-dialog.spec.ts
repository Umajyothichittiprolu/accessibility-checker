import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { apiErrorInterceptor } from '../core/api-error';
import { ScanSummary } from '../core/models';
import { DeleteScanDialog } from './delete-scan-dialog';

// jsdom, the browser stand-in used by the tests, does not open dialogs itself.
HTMLDialogElement.prototype.showModal = function () {
  this.open = true;
};
HTMLDialogElement.prototype.close = function () {
  this.open = false;
};

const scan = { id: '42', host: 'example.com' } as ScanSummary;

describe('DeleteScanDialog', () => {
  async function openDialog() {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([apiErrorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    const fixture = TestBed.createComponent(DeleteScanDialog);
    const deleted: string[] = [];
    fixture.componentInstance.deleted.subscribe((s) => deleted.push(s.id));
    fixture.detectChanges();
    fixture.componentInstance.open(scan);
    await fixture.whenStable();

    const dialog = (fixture.nativeElement as HTMLElement).querySelector('dialog')!;
    const [keep, remove] = dialog.querySelectorAll('button');
    return {
      dialog,
      keep,
      remove,
      deleted,
      http: TestBed.inject(HttpTestingController),
      stable: () => fixture.whenStable(),
    };
  }

  it('says which report it is about and deletes nothing by itself', async () => {
    const { dialog, http } = await openDialog();
    expect(dialog.open).toBe(true);
    expect(dialog.textContent).toContain('example.com');
    http.verify();
  });

  it('deletes nothing when the user keeps the report', async () => {
    const { dialog, keep, http, deleted } = await openDialog();
    keep.click();
    expect(dialog.open).toBe(false);
    expect(deleted).toEqual([]);
    http.verify();
  });

  it('deletes after confirmation, only once for a double click', async () => {
    const { dialog, remove, http, deleted } = await openDialog();
    remove.click();
    remove.click();
    http.expectOne({ method: 'DELETE', url: '/api/scans/42' }).flush(null);
    expect(dialog.open).toBe(false);
    expect(deleted).toEqual(['42']);
  });

  it('stays open and gives the reason when the server refuses', async () => {
    const { dialog, remove, http, deleted, stable } = await openDialog();
    remove.click();
    http
      .expectOne('/api/scans/42')
      .flush({ detail: 'This check is still running.' }, { status: 409, statusText: 'Conflict' });
    await stable();
    expect(dialog.open).toBe(true);
    expect(dialog.querySelector('[role=alert]')?.textContent).toBe('This check is still running.');
    expect(deleted).toEqual([]);
  });
});
