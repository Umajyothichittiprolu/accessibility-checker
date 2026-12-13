import { DecimalPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { debounceTime, switchMap } from 'rxjs';

import { Announcer } from '../../core/announcer';
import { LOADING, toLoadState } from '../../core/load-state';
import { ReferenceApi } from '../../core/reference-api';
import { ContrastSample } from '../../shared/contrast-sample';
import { ErrorMessage } from '../../shared/error-message';
import { Icon } from '../../shared/icon';
import { LoadingMessage } from '../../shared/loading-message';
import { ColorField } from './color-field';
import { toHexColor } from './hex-color';

/**
 * Compares two colours. The address holds both, so a pair can be shared and
 * survives a reload: /contrast?foreground=%23767676&background=%23ffffff
 *
 * One direction only: a field changes the address, the address changes the
 * inputs below, and the inputs start the request.
 */
@Component({
  selector: 'app-contrast-page',
  imports: [DecimalPipe, ColorField, ContrastSample, ErrorMessage, Icon, LoadingMessage],
  templateUrl: './contrast-page.html',
  styleUrl: './contrast-page.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ContrastPage {
  private readonly api = inject(ReferenceApi);
  private readonly router = inject(Router);
  private readonly textColor = viewChild.required<ColorField>('textColor');

  /** Query parameters. Anything that is no colour falls back to the default. */
  readonly foreground = input('', { transform: colorOr('#767676') });
  readonly background = input('', { transform: colorOr('#ffffff') });

  private readonly attempt = signal(1);
  private readonly request = computed(() => ({
    foreground: this.foreground(),
    background: this.background(),
    attempt: this.attempt(),
  }));

  protected readonly state = toSignal(
    toObservable(this.request).pipe(
      // Dragging in the colour picker gives many colours per second.
      debounceTime(150),
      switchMap(({ foreground, background }) =>
        this.api.contrast(foreground, background).pipe(toLoadState()),
      ),
    ),
    { initialValue: LOADING },
  );

  protected readonly result = computed(() => {
    const state = this.state();
    return state.status === 'ready' ? state.value : null;
  });

  protected readonly levels = computed(() => {
    const passes = this.result()?.passes;
    return passes
      ? [
          { name: 'Normal text', level: 'AA', needs: 4.5, passes: passes.aaNormal },
          { name: 'Large text', level: 'AA', needs: 3, passes: passes.aaLarge },
          { name: 'Normal text', level: 'AAA', needs: 7, passes: passes.aaaNormal },
          { name: 'Large text', level: 'AAA', needs: 4.5, passes: passes.aaaLarge },
        ]
      : [];
  });

  constructor() {
    const announcer = inject(Announcer);
    effect(() => {
      const result = this.result();
      if (result) {
        const verdict = result.passes.aaNormal ? 'enough' : 'not enough';
        announcer.say(`Contrast ${result.ratio} to 1, ${verdict} for normal text.`);
      }
    });
  }

  protected setColors(colors: { foreground?: string; background?: string }): void {
    void this.router.navigate([], {
      queryParams: { foreground: this.foreground(), background: this.background(), ...colors },
      replaceUrl: true, // the Back button leaves the tool, not the last colour
      scroll: 'manual',
    });
  }

  protected useSuggestion(color: string): void {
    this.setColors({ foreground: color });
    // The button goes away with the suggestion, so move focus to the field that changed.
    this.textColor().focus();
  }

  protected swap(): void {
    this.setColors({ foreground: this.background(), background: this.foreground() });
  }

  protected retry(): void {
    this.attempt.update((attempt) => attempt + 1);
  }
}

function colorOr(fallback: string): (value?: string) => string {
  return (value) => toHexColor(value ?? '') ?? fallback;
}
