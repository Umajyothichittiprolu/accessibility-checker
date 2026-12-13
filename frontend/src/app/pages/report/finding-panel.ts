import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';

import { SEVERITY_LABELS } from '../../shared/severity';
import { SeverityMarker } from '../../shared/severity-marker';
import { MarkerGroup } from './marker-groups';
import { ReportState } from './report-state';

/** The note under the screenshot: what the selected marker means, and where to go next. */
@Component({
  selector: 'app-finding-panel',
  imports: [SeverityMarker],
  templateUrl: './finding-panel.html',
  styleUrl: './finding-panel.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class FindingPanel {
  protected readonly state = inject(ReportState);

  readonly groups = input.required<MarkerGroup[]>();

  protected readonly labels = SEVERITY_LABELS;
  protected readonly selected = this.state.selectedFinding;

  /** "2 of 5" when several markers lie in the same place. */
  protected readonly placeInGroup = computed(() => {
    const selected = this.selected();
    const group = this.groups().find((g) => g.findings.some((finding) => finding === selected));
    return selected && group && group.findings.length > 1
      ? { index: group.findings.indexOf(selected) + 1, size: group.findings.length }
      : null;
  });

  private readonly markedNumbers = computed(() =>
    this.state
      .visibleFindings()
      .filter((finding) => finding.marker)
      .map((finding) => finding.number),
  );
  protected readonly hasMarkers = computed(() => this.markedNumbers().length > 0);

  /** Goes round: after the last marker comes the first one. */
  protected step(by: 1 | -1): void {
    const numbers = this.markedNumbers();
    const current = numbers.indexOf(this.selected()?.number ?? 0);
    const start = current === -1 && by === -1 ? 0 : current;
    this.state.select(numbers[(start + by + numbers.length) % numbers.length]);
  }
}
