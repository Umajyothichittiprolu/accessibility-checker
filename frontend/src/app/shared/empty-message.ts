import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** Shown when a list loaded fine but has nothing in it. The content says what to do next. */
@Component({
  selector: 'app-empty-message',
  template: `
    <p class="title">{{ title() }}</p>
    <ng-content />
  `,
  styles: `
    :host {
      display: block;
      padding: 1.5rem;
      background: var(--ac-board);
    }

    .title {
      margin-bottom: 0.25rem;
      font-size: 1.125rem;
      font-weight: 700;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EmptyMessage {
  readonly title = input.required<string>();
}
