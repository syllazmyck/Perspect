import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { App } from './app';

describe('App', () => {
  let httpTesting: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideHttpClient(), provideHttpClientTesting()]
    }).compileComponents();

    httpTesting = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpTesting.verify();
  });

  it('should create the app', () => {
    const fixture = TestBed.createComponent(App);
    httpTesting.expectOne('/api/collection/status').flush({
      total_ticks: 1,
      persisted_ticks: 1,
      persisted_ticks_with_last: 1,
      tracked_symbols: ['EURUSD'],
      last_tick_at: '2026-03-24T00:00:00Z',
      last_source: 'metatrader',
      capture_mode: 'push-api',
      buffer_size: 2000,
      storage_backend: 'postgresql'
    });
    httpTesting.expectOne('/api/collection/coverage').flush({
      quote_ticks: 1,
      trade_ticks: 1,
      book_snapshots: 0,
      book_events: 0,
      instruments: 1,
      ticks_with_last: 1,
      notes: []
    });
    httpTesting.expectOne('/api/collection/instruments').flush([]);
    httpTesting.expectOne((req) => req.url === '/api/collection/ticks/history').flush({
      items: [],
      total: 0,
      limit: 12,
      offset: 0
    });
    httpTesting.expectOne((req) => req.url === '/api/collection/events/matrix').flush({
      symbol: 'EURUSD',
      reference_tick_at: '2026-03-24T00:00:00Z',
      rows: [
        {
          event_id: 'last_changed',
          title: 'Last alterado',
          description: 'O preco do ultimo negocio mudou.',
          availability: 'needs_last_feed',
          rank: 1,
          count_30s: 0,
          count_1m: 1,
          count_3m: 1,
          count_5m: 1,
          count_10m: 1,
          count_15m: 1,
          count_30m: 1,
          count_1h: 1
        },
        {
          event_id: 'bid_changed',
          title: 'Bid alterado',
          description: 'O melhor comprador mudou em relacao ao tick anterior.',
          availability: 'derivable_now',
          rank: 8,
          count_30s: 3,
          count_1m: 3,
          count_3m: 3,
          count_5m: 3,
          count_10m: 3,
          count_15m: 3,
          count_30m: 3,
          count_1h: 3
        }
      ],
    });
    const app = fixture.componentInstance;
    expect(app).toBeTruthy();
  });

  it('should render project shell', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    httpTesting.expectOne('/api/collection/status').flush({
      total_ticks: 1,
      persisted_ticks: 1,
      persisted_ticks_with_last: 1,
      tracked_symbols: ['EURUSD'],
      last_tick_at: '2026-03-24T00:00:00Z',
      last_source: 'metatrader',
      capture_mode: 'push-api',
      buffer_size: 2000,
      storage_backend: 'postgresql'
    });
    httpTesting.expectOne('/api/collection/coverage').flush({
      quote_ticks: 1,
      trade_ticks: 1,
      book_snapshots: 0,
      book_events: 0,
      instruments: 1,
      ticks_with_last: 1,
      notes: []
    });
    httpTesting.expectOne('/api/collection/instruments').flush([]);
    httpTesting.expectOne((req) => req.url === '/api/collection/ticks/history').flush({
      items: [],
      total: 0,
      limit: 12,
      offset: 0
    });
    httpTesting.expectOne((req) => req.url === '/api/collection/events/matrix').flush({
      symbol: 'EURUSD',
      reference_tick_at: '2026-03-24T00:00:00Z',
      rows: [
        {
          event_id: 'last_changed',
          title: 'Last alterado',
          description: 'O preco do ultimo negocio mudou.',
          availability: 'needs_last_feed',
          rank: 1,
          count_30s: 0,
          count_1m: 1,
          count_3m: 1,
          count_5m: 1,
          count_10m: 1,
          count_15m: 1,
          count_30m: 1,
          count_1h: 1
        },
        {
          event_id: 'bid_changed',
          title: 'Bid alterado',
          description: 'O melhor comprador mudou em relacao ao tick anterior.',
          availability: 'derivable_now',
          rank: 8,
          count_30s: 3,
          count_1m: 3,
          count_3m: 3,
          count_5m: 3,
          count_10m: 3,
          count_15m: 3,
          count_30m: 3,
          count_1h: 3
        }
      ],
    });
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('.eyebrow')?.textContent).toContain('Perspect');
  });
});
