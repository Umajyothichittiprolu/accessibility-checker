import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

/** Says what went wrong and offers to try again. */
@Component({
  selector: 'app-error-message',
  template: `
    <div role="alert">
      <h2>{{ title() }}</h2>
      <p>{{ message() }}</p>
    </div>
    <button type="button" class="btn btn-outline-primary" (click)="retry.emit()">Try again</button>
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
}
