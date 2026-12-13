import {
  afterRenderEffect,
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  inject,
  input,
  signal,
  untracked,
  viewChild,
  viewChildren,
} from '@angular/core';

import { Screenshot } from '../../core/models';
import { SEVERITY_LABELS } from '../../shared/severity';
import { SeverityMarker } from '../../shared/severity-marker';
import { FindingPanel } from './finding-panel';
import { Finding } from './findings';
import { groupMarkers, MarkerGroup } from './marker-groups';
import { ReportState } from './report-state';

/** Room one marker needs, so that every marker can be pressed on its own. */
const MIN_GAP = { x: 40, y: 34 };

/**
 * The screenshot with a numbered marker on every affected element it shows.
 *
 * Keyboard: all markers together are one Tab stop, and the arrow keys move
 * between them. Otherwise people would have to press Tab up to 600 times.
 */
@Component({
  selector: 'app-screenshot-board',
  imports: [SeverityMarker, FindingPanel],
  templateUrl: './screenshot-board.html',
  styleUrl: './screenshot-board.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ScreenshotBoard {
  protected readonly state = inject(ReportState);

  readonly screenshot = input.required<Screenshot>();
  readonly host = input.required<string>();

  private readonly scroller = viewChild.required<ElementRef<HTMLElement>>('scroller');
  private readonly sheet = viewChild<ElementRef<HTMLElement>>('sheet');
  private readonly buttons = viewChildren<ElementRef<HTMLButtonElement>>('marker');

  protected readonly imageFailed = signal(false);
  protected readonly actualSize = signal(false);
  private readonly drawnSize = signal({ width: 0, height: 0 });

  protected readonly groups = computed(() =>
    groupMarkers(this.state.visibleFindings(), this.drawnSize(), MIN_GAP),
  );
  protected readonly unmarkedCount = computed(
    () => this.state.visibleFindings().filter((finding) => !finding.marker).length,
  );

  private readonly lastFocused = signal<number | null>(null);
  /** The one marker that the Tab key reaches. */
  protected readonly tabStop = computed(() => Math.max(this.groupIndexOf(this.lastFocused()), 0));

  constructor() {
    this.measureSheet();

    // Bring the selected element into view, whatever selected it.
    afterRenderEffect(() => {
      const marker = this.state.selectedFinding()?.marker;
      const { width, height } = this.drawnSize();
      if (marker) {
        const scroller = this.scroller().nativeElement;
        scroller.scrollTo({
          left: (marker.left / 100) * width - scroller.clientWidth / 3,
          top: (marker.top / 100) * height - scroller.clientHeight / 3,
        });
      }
    });

    afterRenderEffect(() => {
      const request = this.state.focusRequest();
      if (request?.place === 'screenshot') {
        // Only a new request may move focus, not a new grouping.
        const button = untracked(() => this.buttons()[this.groupIndexOf(request.number)]);
        button.nativeElement.focus();
      }
    });
  }

  /** Pressing a group again goes to the next finding in it. */
  protected press(group: MarkerGroup): void {
    const numbers = group.findings.map((finding) => finding.number);
    const current = numbers.indexOf(this.state.selectedNumber() ?? 0);
    this.state.select(numbers[(current + 1) % numbers.length]);
  }

  protected moveFocus(event: KeyboardEvent, index: number): void {
    const last = this.groups().length - 1;
    const targets: Partial<Record<string, number>> = {
      ArrowRight: Math.min(index + 1, last),
      ArrowDown: Math.min(index + 1, last),
      ArrowLeft: Math.max(index - 1, 0),
      ArrowUp: Math.max(index - 1, 0),
      Home: 0,
      End: last,
    };
    const target = targets[event.key];
    if (target !== undefined) {
      event.preventDefault(); // the arrow keys would scroll
      this.buttons()[target].nativeElement.focus();
    }
  }

  protected rememberFocus(group: MarkerGroup): void {
    this.lastFocused.set(group.findings[0].number);
  }

  /** A group shows its first finding, or the selected one if that is in it. */
  protected shownFinding(group: MarkerGroup): Finding {
    const selected = this.state.selectedFinding();
    return selected && group.findings.includes(selected) ? selected : group.findings[0];
  }

  protected isSelected(group: MarkerGroup): boolean {
    return this.shownFinding(group) === this.state.selectedFinding();
  }

  protected label(group: MarkerGroup): string {
    const { number, issue } = this.shownFinding(group);
    const others = group.findings.length - 1;
    const severity = SEVERITY_LABELS[issue.severity].toLowerCase();
    return (
      `Number ${number}, ${severity}: ${issue.title}` +
      (others ? `, and ${others} more close by` : '')
    );
  }

  private groupIndexOf(number: number | null): number {
    return this.groups().findIndex((group) => group.findings.some((f) => f.number === number));
  }

  /** Keeps `drawnSize` up to date when the window or the zoom changes. */
  private measureSheet(): void {
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      this.drawnSize.set({ width, height });
    });
    afterRenderEffect(() => {
      observer.disconnect();
      const sheet = this.sheet()?.nativeElement;
      if (sheet) {
        observer.observe(sheet);
      }
    });
    inject(DestroyRef).onDestroy(() => {
      observer.disconnect();
    });
  }
}
