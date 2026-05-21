import { HttpClient, HttpParams } from '@angular/common/http';
import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

type TickSide = 'buy' | 'sell' | 'unknown';
type TickSource = 'metatrader' | 'manual' | 'replay';

interface CollectionStatusResponse {
  total_ticks: number;
  persisted_ticks: number;
  persisted_ticks_with_last: number;
  tracked_symbols: string[];
  last_tick_at: string | null;
  last_source: TickSource | null;
  capture_mode: string;
  buffer_size: number;
  storage_backend: string;
}

interface CoverageResponse {
  quote_ticks: number;
  trade_ticks: number;
  book_snapshots: number;
  book_events: number;
  instruments: number;
  ticks_with_last: number;
  notes: string[];
}

interface InstrumentMetadataResponse {
  symbol: string;
  source: TickSource;
  updated_at: string;
  asset_class: string | null;
  venue: string | null;
  digits: number | null;
  point: number | null;
  tick_size: number | null;
  tick_value: number | null;
  contract_size: number | null;
  volume_min: number | null;
  volume_max: number | null;
  volume_step: number | null;
  currency_base: string | null;
  currency_profit: string | null;
  currency_margin: string | null;
}

interface TickRecord {
  id: string;
  source: TickSource;
  symbol: string;
  timestamp: string;
  received_at: string;
  bid: number | null;
  ask: number | null;
  last: number | null;
  volume: number | null;
  spread: number | null;
  side: TickSide;
  flags: string[];
  metadata: Record<string, string | number | boolean | null>;
  changed_fields: string[];
  primary_event_type: string;
  primary_event_flags: string[];
}

interface TickHistoryResponse {
  items: TickRecord[];
  total: number;
  limit: number;
  offset: number;
}

interface TickFilters {
  symbol: string;
  source: '' | TickSource;
}

interface CaptureCard {
  title: string;
  value: number;
  detail: string;
}

interface LiveEventCount {
  event_id: string;
  count: number;
  last_seen_at: string | null;
}

interface LiveEventSummaryResponse {
  symbol: string | null;
  window_size: number;
  latest_tick_at: string | null;
  event_counts: LiveEventCount[];
  latest_events: TickRecord[];
}

interface EventTaxonomyItem {
  event_id: string;
  title: string;
  description: string;
  availability: string;
  depends_on: string[];
}

interface EventTaxonomyCategory {
  category: string;
  title: string;
  items: EventTaxonomyItem[];
}

interface EventTaxonomyGroup {
  group: string;
  title: string;
  description: string;
  categories: EventTaxonomyCategory[];
}

interface EventTaxonomyResponse {
  total_events: number;
  groups: EventTaxonomyGroup[];
}

interface EventMatrixRow {
  event_id: string;
  title: string;
  description: string;
  availability: string;
  rank: number;
  count_30s: number;
  count_1m: number;
  count_3m: number;
  count_5m: number;
  count_10m: number;
  count_15m: number;
  count_30m: number;
  count_1h: number;
}

interface EventMatrixResponse {
  symbol: string | null;
  reference_tick_at: string | null;
  rows: EventMatrixRow[];
}

@Component({
  selector: 'app-root',
  imports: [FormsModule],
  templateUrl: './app.html',
  styleUrl: './app.scss'
})
export class App implements OnInit, OnDestroy {
  private readonly http = inject(HttpClient);
  private refreshTimer: ReturnType<typeof setInterval> | null = null;

  protected readonly status = signal<CollectionStatusResponse | null>(null);
  protected readonly coverage = signal<CoverageResponse | null>(null);
  protected readonly instruments = signal<InstrumentMetadataResponse[]>([]);
  protected readonly history = signal<TickHistoryResponse | null>(null);
  protected readonly eventMatrix = signal<EventMatrixResponse | null>(null);
  protected readonly loading = signal(true);
  protected readonly historyLoading = signal(false);
  protected readonly refreshing = signal(false);
  protected readonly error = signal('');
  protected readonly historyError = signal('');
  protected readonly filters = signal<TickFilters>({
    symbol: '',
    source: 'metatrader'
  });

  private readonly pageSize = 12;
  private readonly refreshIntervalMs = 5000;
  protected currentOffset = 0;

  ngOnInit(): void {
    this.loadDashboard(true);
    this.refreshTimer = setInterval(() => this.loadDashboard(false), this.refreshIntervalMs);
  }

  ngOnDestroy(): void {
    if (this.refreshTimer) {
      clearInterval(this.refreshTimer);
    }
  }

  protected applyFilters(): void {
    this.currentOffset = 0;
    this.loadHistory(false);
    this.loadEventMatrix();
  }

  protected previousPage(): void {
    this.currentOffset = Math.max(0, this.currentOffset - this.pageSize);
    this.loadHistory(false);
  }

  protected nextPage(): void {
    const total = this.history()?.total ?? 0;
    if (this.currentOffset + this.pageSize >= total) {
      return;
    }

    this.currentOffset += this.pageSize;
    this.loadHistory(false);
  }

  protected updateFilter<K extends keyof TickFilters>(key: K, value: TickFilters[K]): void {
    this.filters.update((current) => ({
      ...current,
      [key]: value
    }));
  }

  protected formatDate(value: string | null): string {
    if (!value) {
      return 'Sem dados';
    }

    return new Intl.DateTimeFormat('pt-BR', {
      dateStyle: 'short',
      timeStyle: 'medium'
    }).format(new Date(value));
  }

  protected formatNumber(value: number | null): string {
    if (value === null) {
      return '-';
    }

    return new Intl.NumberFormat('pt-BR', {
      maximumFractionDigits: 6
    }).format(value);
  }

  protected pageLabel(): string {
    const data = this.history();
    if (!data || data.total === 0) {
      return 'Nenhum tick encontrado';
    }

    const start = this.currentOffset + 1;
    const end = Math.min(this.currentOffset + data.items.length, data.total);
    return `${start}-${end} de ${data.total}`;
  }

  protected captureCards(): CaptureCard[] {
    const status = this.status();
    const coverage = this.coverage();

    return [
      { title: 'market_ticks', value: status?.persisted_ticks ?? 0, detail: 'trilha consolidada' },
      { title: 'quote_ticks', value: coverage?.quote_ticks ?? 0, detail: 'ticks com bid/ask' },
      { title: 'trade_ticks', value: coverage?.trade_ticks ?? 0, detail: 'ticks com last' },
      { title: 'instrument_metadata', value: coverage?.instruments ?? 0, detail: 'metadados ativos' },
      { title: 'book_snapshots', value: coverage?.book_snapshots ?? 0, detail: 'livro em snapshot' },
      { title: 'book_events', value: coverage?.book_events ?? 0, detail: 'livro incremental' }
    ];
  }

  protected activeInstrument(): InstrumentMetadataResponse | null {
    const selectedSymbol = this.filters().symbol.trim().toUpperCase();
    return this.instruments().find((instrument) => instrument.symbol.toUpperCase() === selectedSymbol) ?? null;
  }

  protected lastAvailabilityLabel(): string {
    const status = this.status();
    if (!status) {
      return 'Sem leitura ainda';
    }

    if (status.persisted_ticks_with_last === 0) {
      return 'Feed atual sem last';
    }

    return `${status.persisted_ticks_with_last} ticks com last`;
  }

  protected currentRefreshLabel(): string {
    return `${this.refreshIntervalMs / 1000}s`;
  }

  protected eventLabel(eventId: string): string {
    const title = this.eventMatrix()?.rows.find((row) => row.event_id === eventId)?.title;
    return title ?? eventId.replaceAll('_', ' ');
  }

  protected availabilityLabel(value: string): string {
    const labels: Record<string, string> = {
      active: 'ativo',
      derivable_now: 'derivavel agora',
      needs_last_feed: 'depende de last',
      ready_structure: 'estrutura pronta',
      feed_dependent: 'depende do feed',
      future_derivation: 'fase futura'
    };

    return labels[value] ?? value;
  }

  protected matrixRows(): EventMatrixRow[] {
    return this.eventMatrix()?.rows ?? [];
  }

  private loadDashboard(initialLoad: boolean): void {
    if (!initialLoad) {
      this.refreshing.set(true);
    }

    this.http.get<CollectionStatusResponse>('/api/collection/status').subscribe({
      next: (status) => {
        this.status.set(status);
        this.syncFilterSymbol(status.tracked_symbols);
        this.loadCoverage();
        this.loadInstruments();
        this.loadHistory(!initialLoad);
        this.loadEventMatrix();
        if (initialLoad) {
          this.loading.set(false);
        }
        this.refreshing.set(false);
      },
      error: () => {
        this.error.set('Nao foi possivel carregar o status da coleta.');
        this.loading.set(false);
        this.refreshing.set(false);
      }
    });
  }

  private loadCoverage(): void {
    this.http.get<CoverageResponse>('/api/collection/coverage').subscribe({
      next: (coverage) => this.coverage.set(coverage),
      error: () => this.error.set('Nao foi possivel carregar a cobertura das tabelas.')
    });
  }

  private loadInstruments(): void {
    this.http.get<InstrumentMetadataResponse[]>('/api/collection/instruments').subscribe({
      next: (instruments) => this.instruments.set(instruments),
      error: () => this.error.set('Nao foi possivel carregar os metadados dos instrumentos.')
    });
  }

  private loadHistory(silentRefresh = false): void {
    const hasRenderedHistory = this.history() !== null;
    if (!silentRefresh || !hasRenderedHistory) {
      this.historyLoading.set(true);
    }
    this.historyError.set('');

    let params = new HttpParams()
      .set('limit', this.pageSize)
      .set('offset', this.currentOffset);

    const filters = this.filters();
    if (filters.symbol.trim()) {
      params = params.set('symbol', filters.symbol.trim().toUpperCase());
    }

    if (filters.source) {
      params = params.set('source', filters.source);
    }

    this.http.get<TickHistoryResponse>('/api/collection/ticks/history', { params }).subscribe({
      next: (history) => {
        this.history.set(history);
        this.historyLoading.set(false);
      },
      error: () => {
        this.historyError.set('Nao foi possivel consultar o historico persistido.');
        this.historyLoading.set(false);
      }
    });
  }

  private loadEventMatrix(): void {
    let params = new HttpParams();
    const symbol = this.filters().symbol.trim();
    if (symbol) {
      params = params.set('symbol', symbol.toUpperCase());
    }

    this.http.get<EventMatrixResponse>('/api/collection/events/matrix', { params }).subscribe({
      next: (matrix) => this.eventMatrix.set(matrix),
      error: () => this.error.set('Nao foi possivel carregar a matriz temporal de eventos.')
    });
  }

  private syncFilterSymbol(trackedSymbols: string[]): void {
    const currentSymbol = this.filters().symbol.trim().toUpperCase();
    const normalizedTrackedSymbols = trackedSymbols.map((symbol) => symbol.toUpperCase());

    if (normalizedTrackedSymbols.length > 0 && !normalizedTrackedSymbols.includes(currentSymbol)) {
      this.updateFilter('symbol', normalizedTrackedSymbols[0]);
    }
  }
}
