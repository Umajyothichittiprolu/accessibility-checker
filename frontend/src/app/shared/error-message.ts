import { ChangeDetectionStrategy, Component, DOCUMENT, inject, input, output } from '@angular/core';

/** Says what went wrong and offers to try again. */
@Component({
  selector: 'app-error-message',
  template: `
    <div role="alert">
      <h2>{{ title() }}</h2>
      <p>{{ message() }}</p>
    </div>
    <button type="button" class="btn btn-outline-primary" (click)="tryAgain()">Try again</button>
  `,
  styles: `
    :host {
      display: block;
      padding: 1.25rem 1.5rem 1.5rem;
      border: 2px solid var(--ac-critical);
      border-left-width: 12px;
    }

    h2 {
      font-size: 1.375rem;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ErrorMessage {
  readonly title = input('This did not work');
  readonly message = input.required<string>();
  readonly retry = output();
  private readonly document = inject(DOCUMENT);

  protected tryAgain(): void {
    // This message goes away now. Without a new place, keyboard users would be
    // thrown back to the top of the page.
    this.document.querySelector('main')?.focus({ preventScroll: true });
    this.retry.emit();
  }
}
