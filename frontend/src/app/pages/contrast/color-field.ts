import {
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  input,
  linkedSignal,
  output,
  viewChild,
} from '@angular/core';

import { toHexColor } from './hex-color';

/** One colour, as text and as the browser's colour picker. Both stay in step. */
@Component({
  selector: 'app-color-field',
  template: `
    <label class="form-label" [for]="fieldId()">{{ label() }}</label>
    <div class="row">
      <input
        #picker
        type="color"
        [attr.aria-label]="label() + ', colour picker'"
        [value]="color()"
        (input)="pick(picker.value)"
      />
      <input
        #field
        type="text"
        class="form-control"
        autocomplete="off"
        spellcheck="false"
        [id]="fieldId()"
        [value]="text()"
        (input)="type(field.value)"
        (blur)="tidy()"
        [attr.aria-invalid]="isInvalid() || null"
        [attr.aria-describedby]="isInvalid() ? fieldId() + '-error' : null"
      />
    </div>
    @if (isInvalid()) {
      <p class="error" [id]="fieldId() + '-error'">Write a hex code such as #1a2b3c.</p>
    }
  `,
  styleUrl: './color-field.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ColorField {
  private readonly field = viewChild.required<ElementRef<HTMLInputElement>>('field');

  readonly fieldId = input.required<string>();
  readonly label = input.required<string>();
  /** Always a valid #rrggbb colour. */
  readonly color = input.required<string>();
  readonly colorChange = output<string>();

  /** What is in the text field. It may be half typed, so it can differ from `color`. */
  protected readonly text = linkedSignal(() => this.color());
  protected readonly isInvalid = computed(() => toHexColor(this.text()) === null);

  focus(): void {
    this.field().nativeElement.focus();
  }

  protected type(text: string): void {
    this.text.set(text);
    // "#123" is a colour, but also the start of "#123456". Wait for the rest
    // or for the user to leave the field.
    if (text.replace('#', '').trim().length === 6) {
      this.tidy();
    }
  }

  protected pick(color: string): void {
    this.text.set(color);
    this.tidy();
  }

  protected tidy(): void {
    const color = toHexColor(this.text());
    if (color) {
      this.text.set(color);
      if (color !== this.color()) {
        this.colorChange.emit(color);
      }
    }
  }
}
