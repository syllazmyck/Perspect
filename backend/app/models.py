from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

TickSide = Literal["buy", "sell", "unknown"]
TickSource = Literal["metatrader", "manual", "replay"]
BookSide = Literal["bid", "ask", "unknown"]
EventAvailability = Literal[
    "active",
    "derivable_now",
    "needs_last_feed",
    "ready_structure",
    "feed_dependent",
    "future_derivation",
]


class TickInput(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    timestamp: datetime
    bid: float | None = None
    ask: float | None = None
    last: float | None = None
    volume: float | None = None
    side: TickSide = "unknown"
    flags: list[str] = Field(default_factory=list)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class TickIngestRequest(BaseModel):
    source: TickSource = "metatrader"
    ticks: list[TickInput] = Field(..., min_length=1, max_length=5000)


class TickRecord(BaseModel):
    id: str
    source: TickSource
    symbol: str
    timestamp: datetime
    received_at: datetime
    bid: float | None = None
    ask: float | None = None
    last: float | None = None
    volume: float | None = None
    spread: float | None = None
    side: TickSide = "unknown"
    flags: list[str] = Field(default_factory=list)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    changed_fields: list[str] = Field(default_factory=list)
    primary_event_type: str = "tick_received"
    primary_event_flags: list[str] = Field(default_factory=list)


class TickIngestResponse(BaseModel):
    accepted: int
    symbols: list[str]
    last_timestamp: datetime | None = None


class TickCollectionStats(BaseModel):
    total_ticks: int
    persisted_ticks: int
    persisted_ticks_with_last: int
    tracked_symbols: list[str]
    last_tick_at: datetime | None = None
    last_source: TickSource | None = None
    capture_mode: str
    buffer_size: int
    storage_backend: str


class TickCollectionConfig(BaseModel):
    provider: str
    ingestion_mode: str
    database_url: str
    supported_sources: list[TickSource]
    expected_fields: list[str]
    notes: list[str]


class TickHistoryResponse(BaseModel):
    items: list[TickRecord]
    total: int
    limit: int
    offset: int


class InstrumentMetadata(BaseModel):
    symbol: str
    source: TickSource
    updated_at: datetime
    asset_class: str | None = None
    venue: str | None = None
    digits: int | None = None
    point: float | None = None
    tick_size: float | None = None
    tick_value: float | None = None
    contract_size: float | None = None
    volume_min: float | None = None
    volume_max: float | None = None
    volume_step: float | None = None
    currency_base: str | None = None
    currency_profit: str | None = None
    currency_margin: str | None = None
    expiration: str | None = None
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class BookLevelInput(BaseModel):
    side: BookSide
    level_index: int = Field(ge=0, le=2000)
    price: float
    volume: float | None = None
    order_count: int | None = None
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class BookSnapshotInput(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    timestamp: datetime
    best_bid: float | None = None
    best_ask: float | None = None
    is_incremental: bool = False
    levels: list[BookLevelInput] = Field(default_factory=list, max_length=4000)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class BookSnapshotIngestRequest(BaseModel):
    source: TickSource = "metatrader"
    snapshots: list[BookSnapshotInput] = Field(..., min_length=1, max_length=500)


class BookSnapshotRecord(BaseModel):
    id: str
    source: TickSource
    symbol: str
    timestamp: datetime
    received_at: datetime
    best_bid: float | None = None
    best_ask: float | None = None
    spread: float | None = None
    depth_levels: int
    is_incremental: bool
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    levels: list[BookLevelInput] = Field(default_factory=list)


class BookSnapshotIngestResponse(BaseModel):
    accepted: int
    symbols: list[str]
    last_timestamp: datetime | None = None


class PrimaryDataCoverage(BaseModel):
    quote_ticks: int
    trade_ticks: int
    book_snapshots: int
    book_events: int
    instruments: int
    ticks_with_last: int
    notes: list[str]


class EventTaxonomyItem(BaseModel):
    event_id: str
    title: str
    description: str
    availability: EventAvailability
    depends_on: list[str] = Field(default_factory=list)


class EventTaxonomyCategory(BaseModel):
    category: str
    title: str
    items: list[EventTaxonomyItem] = Field(default_factory=list)


class EventTaxonomyGroup(BaseModel):
    group: str
    title: str
    description: str
    categories: list[EventTaxonomyCategory] = Field(default_factory=list)


class EventTaxonomyResponse(BaseModel):
    total_events: int
    groups: list[EventTaxonomyGroup]


class LiveEventCount(BaseModel):
    event_id: str
    count: int
    last_seen_at: datetime | None = None


class LiveEventSummaryResponse(BaseModel):
    symbol: str | None = None
    window_size: int
    latest_tick_at: datetime | None = None
    event_counts: list[LiveEventCount] = Field(default_factory=list)
    latest_events: list[TickRecord] = Field(default_factory=list)


class EventWindowMatrixRow(BaseModel):
    event_id: str
    title: str
    description: str
    availability: EventAvailability
    rank: int
    count_30s: int = 0
    count_1m: int = 0
    count_3m: int = 0
    count_5m: int = 0
    count_10m: int = 0
    count_15m: int = 0
    count_30m: int = 0
    count_1h: int = 0


class EventWindowMatrixResponse(BaseModel):
    symbol: str | None = None
    reference_tick_at: datetime | None = None
    rows: list[EventWindowMatrixRow] = Field(default_factory=list)
