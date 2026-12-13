import { computed, Injectable, signal } from '@angular/core';

import { Scan, Severity } from '../../core/models';
import { numberFindings } from './findings';

export interface FocusRequest {
  place: 'list' | 'screenshot';
  number: number;
}

/**
 * What the list, the screenshot and the filter of one report share.
 * ReportView provides it, so every open report has its own.
 */
@Injectable()
export class ReportState {
  readonly scan = signal<Scan | null>(null);
  readonly severity = signal<Severity | null>(null);

  // Writable only in here. Others call the methods below.
  private readonly selected = signal<number | null>(null);
  private readonly open = signal<ReadonlySet<string>>(new Set());
  private readonly request = signal<FocusRequest | null>(null);

  readonly selectedNumber = this.selected.asReadonly();
  readonly openRules = this.open.asReadonly();
  readonly focusRequest = this.request.asReadonly();

  /** Numbers come from the whole report, so they stay the same while filtering. */
  private readonly numbered = computed(() => {
    const scan = this.scan();
    return scan ? numberFindings(scan.issues, scan.screenshot) : [];
  });

  readonly visibleIssues = computed(() => {
    const severity = this.severity();
    return this.numbered().filter(({ issue }) => !severity || issue.severity === severity);
  });

  readonly visibleFindings = computed(() => this.visibleIssues().flatMap((n) => n.findings));

  readonly selectedFinding = computed(
    () => this.visibleFindings().find((f) => f.number === this.selected()) ?? null,
  );

  filterBy(severity: Severity | null): void {
    this.severity.set(severity);
    if (!this.selectedFinding()) {
      this.selected.set(null); // the filter hides it
    }
  }

  toggleRule(ruleId: string): void {
    const open = new Set(this.open());
    if (!open.delete(ruleId)) {
      open.add(ruleId);
    }
    this.open.set(open);
  }

  select(number: number): void {
    this.selected.set(number);
  }

  /** Opens the finding in the list and moves keyboard focus there. */
  showInList(number: number): void {
    this.select(number);
    const ruleId = this.selectedFinding()?.issue.ruleId;
    if (ruleId) {
      this.open.update((open) => new Set(open).add(ruleId));
      this.focusInList(number);
    }
  }

  focusInList(number: number): void {
    this.request.set({ place: 'list', number });
  }

  /** Scrolls the screenshot to the marker and moves keyboard focus there. */
  showOnScreenshot(number: number): void {
    this.select(number);
    this.request.set({ place: 'screenshot', number });
  }
}
