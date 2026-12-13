import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  output,
  signal,
  viewChild,
} from '@angular/core';
import {
  AbstractControl,
  FormControl,
  ReactiveFormsModule,
  ValidationErrors,
} from '@angular/forms';

import { errorMessage } from '../core/api-error';
import { ScanSummary } from '../core/models';
import { ScansApi } from '../core/scans-api';

const MAX_LENGTH = 2048;

/** The address field that starts a check. */
@Component({
  selector: 'app-scan-form',
  imports: [ReactiveFormsModule],
  templateUrl: './scan-form.html',
  styleUrl: './scan-form.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ScanForm {
  private readonly api = inject(ScansApi);
  private readonly field = viewChild.required<ElementRef<HTMLInputElement>>('field');

  readonly started = output<ScanSummary>();

  protected readonly address = new FormControl('', {
    nonNullable: true,
    validators: webAddressValidator,
  });
  protected readonly error = signal<string | null>(null);
  protected readonly sending = signal(false);

  protected submit(): void {
    if (this.sending()) {
      return;
    }
    if (this.address.invalid) {
      this.showError((this.address.errors as { message: string }).message);
      return;
    }

    this.error.set(null);
    this.sending.set(true);
    this.api.create(this.address.value.trim()).subscribe({
      next: (scan) => {
        this.started.emit(scan);
      },
      error: (error: unknown) => {
        this.sending.set(false);
        // The server knows more, for example that an address is private.
        this.showError(errorMessage(error));
      },
    });
  }

  private showError(message: string): void {
    this.error.set(message);
    this.field().nativeElement.focus();
  }
}

/** Catches typing mistakes early. The server makes the real decision. */
export function webAddressValidator(control: AbstractControl<string>): ValidationErrors | null {
  const address = control.value.trim();
  if (address === '') {
    return { message: 'Enter the address of the page you want to check.' };
  }
  if (address.length > MAX_LENGTH) {
    return { message: `This address is too long. The limit is ${MAX_LENGTH} characters.` };
  }
  // Like the server, add https:// when only "example.com" is typed.
  const withScheme = /^[a-z][a-z\d+.-]*:\/\//i.test(address) ? address : `https://${address}`;
  const url = URL.canParse(withScheme) ? new URL(withScheme) : null;
  if (!url || !['http:', 'https:'].includes(url.protocol)) {
    return { message: 'This is not a web address. Try something like example.com.' };
  }
  return null;
}
