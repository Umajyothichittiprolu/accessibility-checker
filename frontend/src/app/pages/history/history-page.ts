import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  ElementRef,
  inject,
  input,
  linkedSignal,
  signal,
  viewChild,
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { switchMap } from 'rxjs';

import { Announcer } from '../../core/announcer';
import { LOADING, toLoadState } from '../../core/load-state';
import { ScansApi } from '../../core/scans-api';
import { DeleteScanDialog } from '../../shared/delete-scan-dialog';
import { EmptyMessage } from '../../shared/empty-message';
import { ErrorMessage } from '../../shared/error-message';
import { LoadingMessage } from '../../shared/loading-message';
import { ScanList } from '../../shared/scan-list';

const PAGE_SIZE = 10;

/** All reports. The address holds the search and the page: /history?search=shop&page=2 */
@Component({
  selector: 'app-history-page',
  imports: [RouterLink, ScanList, DeleteScanDialog, EmptyMessage, ErrorMessage, LoadingMessage],
  templateUrl: './history-page.html',
  styleUrl: './history-page.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HistoryPage {
  private readonly api = inject(ScansApi);
  private readonly router = inject(Router);
  private readonly resultsTitle = viewChild.required<ElementRef<HTMLElement>>('resultsTitle');

  /** Query parameters. */
  readonly search = input('', { transform: (value?: string) => value ?? '' });
  readonly page = input(1, { transform: toPageNumber });

  /** The text in the search field: follows the address, until somebody types. */
  protected readonly searchText = linkedSignal(() => this.search());

  private readonly attempt = signal(1);
  private readonly request = computed(() => ({
    search: this.search(),
    page: this.page(),
    attempt: this.attempt(),
  }));

  protected readonly state = toSignal(
    toObservable(this.request).pipe(
      switchMap(({ page, search }) =>
        this.api.list({ page, pageSize: PAGE_SIZE, search }).pipe(toLoadState()),
      ),
    ),
    { initialValue: LOADING },
  );

  private readonly total = computed(() => {
    const state = this.state();
    return state.status === 'ready' ? state.value.total : null;
  });
  protected readonly pageCount = computed(() =>
    Math.max(Math.ceil((this.total() ?? 0) / PAGE_SIZE), 1),
  );

  constructor() {
    const announcer = inject(Announcer);
    effect(() => {
      const total = this.total();
      if (total !== null) {
        announcer.say(`${total} ${total === 1 ? 'report' : 'reports'} found.`);
      }
    });
  }

  protected runSearch(): void {
    this.open({ search: this.searchText().trim(), page: 1 });
  }

  protected clearSearch(): void {
    this.open({ search: '', page: 1 });
    this.focusResults(); // the button goes away together with the search
  }

  protected goToPage(page: number): void {
    this.open({ search: this.search(), page });
    this.focusResults();
  }

  protected reload(): void {
    this.attempt.update((attempt) => attempt + 1);
  }

  protected afterDelete(): void {
    // The button that opened the dialog goes away together with its row.
    this.focusResults();
    const state = this.state();
    const wasLastOnPage = state.status === 'ready' && state.value.items.length === 1;
    if (wasLastOnPage && this.page() > 1) {
      this.open({ search: this.search(), page: this.page() - 1 });
    } else {
      this.reload();
    }
  }

  private open({ search, page }: { search: string; page: number }): void {
    void this.router.navigate(['/history'], {
      // `null` leaves a parameter out, which keeps the address short.
      queryParams: { search: search || null, page: page > 1 ? page : null },
    });
  }

  private focusResults(): void {
    this.resultsTitle().nativeElement.focus();
  }
}

/** People can type anything into the address, so fall back to page 1. */
function toPageNumber(value: unknown): number {
  const page = Number(value);
  return Number.isInteger(page) && page > 0 ? page : 1;
}
