import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  output,
  signal,
  viewChild,
} from '@angular/core';

import { Announcer } from '../core/announcer';
import { errorMessage } from '../core/api-error';
import { ScanSummary } from '../core/models';
import { ScansApi } from '../core/scans-api';

/**
 * Asks before a report is deleted, then deletes it.
 * The browser's own <dialog> keeps focus inside, closes with Escape and gives
 * focus back to the button that opened it.
 */
@Component({
  selector: 'app-delete-scan-dialog',
  templateUrl: './delete-scan-dialog.html',
  styleUrl: './delete-scan-dialog.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DeleteScanDialog {
  private readonly api = inject(ScansApi);
  private readonly announcer = inject(Announcer);
  private readonly dialog = viewChild.required<ElementRef<HTMLDialogElement>>('dialog');

  readonly deleted = output<ScanSummary>();

  protected readonly scan = signal<ScanSummary | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly deleting = signal(false);

  open(scan: ScanSummary): void {
    this.scan.set(scan);
    this.error.set(null);
    this.dialog().nativeElement.showModal();
  }

  protected close(): void {
    this.dialog().nativeElement.close();
  }

  protected delete(): void {
    const scan = this.scan();
    if (!scan || this.deleting()) {
      return;
    }
    this.error.set(null);
    this.deleting.set(true);
    this.api.delete(scan.id).subscribe({
      next: () => {
        this.deleting.set(false);
        this.close();
        // Both places that use this dialog load the list of reports next.
        this.announcer.sayWithNext(`The report for ${scan.host} was deleted.`);
        this.deleted.emit(scan);
      },
      error: (error: unknown) => {
        this.deleting.set(false);
        this.error.set(errorMessage(error));
      },
    });
  }
}
