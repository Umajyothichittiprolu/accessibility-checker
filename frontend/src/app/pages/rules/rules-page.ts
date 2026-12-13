import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { map, switchMap } from 'rxjs';

import { LOADING, toLoadState } from '../../core/load-state';
import { Rule } from '../../core/models';
import { ReferenceApi } from '../../core/reference-api';
import { EmptyMessage } from '../../shared/empty-message';
import { ErrorMessage } from '../../shared/error-message';
import { LoadingMessage } from '../../shared/loading-message';
import { RuleExplanation } from '../../shared/rule-explanation';
import { SEVERITIES, SEVERITY_LABELS, SEVERITY_MEANINGS } from '../../shared/severity';
import { SeverityMarker } from '../../shared/severity-marker';

/** What we check, how the score works and what a program cannot find. */
@Component({
  selector: 'app-rules-page',
  imports: [EmptyMessage, ErrorMessage, LoadingMessage, RuleExplanation, SeverityMarker],
  templateUrl: './rules-page.html',
  styleUrl: './rules-page.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RulesPage {
  private readonly api = inject(ReferenceApi);

  protected readonly labels = SEVERITY_LABELS;
  protected readonly meanings = SEVERITY_MEANINGS;

  private readonly attempt = signal(1);
  protected readonly state = toSignal(
    toObservable(this.attempt).pipe(
      switchMap(() => this.api.rules().pipe(map(groupBySeverity), toLoadState())),
    ),
    { initialValue: LOADING },
  );

  protected retry(): void {
    this.attempt.update((attempt) => attempt + 1);
  }
}

function groupBySeverity(rules: Rule[]) {
  return SEVERITIES.map((severity) => ({
    severity,
    rules: rules.filter((rule) => rule.severity === severity),
  })).filter((group) => group.rules.length > 0);
}
