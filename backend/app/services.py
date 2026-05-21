from collections import deque
from collections import Counter
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_database_url, get_tick_buffer_size
from app.entities import (
    BookEventEntity,
    BookSnapshotEntity,
    BookSnapshotLevelEntity,
    InstrumentMetadataEntity,
    QuoteTickEntity,
    TickEntity,
    TradeTickEntity,
)
from app.models import (
    BookLevelInput,
    BookSnapshotIngestRequest,
    BookSnapshotIngestResponse,
    BookSnapshotRecord,
    EventTaxonomyResponse,
    EventWindowMatrixResponse,
    EventWindowMatrixRow,
    InstrumentMetadata,
    LiveEventCount,
    LiveEventSummaryResponse,
    PrimaryDataCoverage,
    TickCollectionConfig,
    TickCollectionStats,
    TickHistoryResponse,
    TickIngestRequest,
    TickIngestResponse,
    TickRecord,
)
from app.taxonomy import PRIMARY_EVENT_GROUPS

EVENT_RELEVANCE_ORDER = [
    "last_changed",
    "trade_executed",
    "trade_at_ask",
    "trade_at_bid",
    "trade_inside_spread",
    "quote_and_trade",
    "trade_only",
    "bid_changed",
    "bid_up",
    "bid_down",
    "ask_changed",
    "ask_up",
    "ask_down",
    "bid_ask_changed",
    "spread_changed",
    "spread_narrowed",
    "spread_widened",
    "price_up",
    "price_down",
    "volume_changed",
    "quote_only",
    "same_second_multiple_ticks",
    "no_visible_price_change",
    "duplicate_tick_like",
    "tick_received",
    "trade_aggressor_buy",
    "trade_aggressor_sell",
    "trade_burst",
    "trade_cluster_same_price",
    "trade_cluster_same_side",
    "high_volume_trade",
    "absorption_possible",
    "exhaustion_possible",
    "book_snapshot_received",
    "best_bid_changed",
    "best_ask_changed",
    "top_of_book_changed",
    "book_imbalance_changed",
    "bid_depth_increased",
    "bid_depth_decreased",
    "ask_depth_increased",
    "ask_depth_decreased",
    "level_added",
    "level_removed",
    "level_price_changed",
    "level_volume_changed",
    "book_reset",
    "liquidity_added_bid",
    "liquidity_added_ask",
    "liquidity_removed_bid",
    "liquidity_removed_ask",
    "session_open",
    "session_close",
    "auction_start",
    "auction_end",
    "trading_halt",
    "administrative_event",
]


class TickCollectionService:
    def __init__(self, max_buffer_size: int = 2000) -> None:
        self.max_buffer_size = max_buffer_size
        self._ticks: deque[TickRecord] = deque(maxlen=max_buffer_size)
        self._last_source: str | None = None

    def ingest(self, payload: TickIngestRequest, session: Session) -> TickIngestResponse:
        symbols: set[str] = set()
        metadata_symbols_seen: set[str] = set()
        last_timestamp = None

        for tick in payload.ticks:
            spread = None
            tick_size = self._metadata_float(tick.metadata, "tick_size")
            if tick.bid is not None and tick.ask is not None:
                spread = round(tick.ask - tick.bid, 10)

            record = TickRecord(
                id=str(uuid4()),
                source=payload.source,
                symbol=tick.symbol.upper(),
                timestamp=tick.timestamp,
                received_at=datetime.now(timezone.utc),
                bid=tick.bid,
                ask=tick.ask,
                last=tick.last,
                volume=tick.volume,
                spread=spread,
                side=tick.side,
                flags=tick.flags,
                metadata=tick.metadata,
            )

            self._ticks.append(record)
            self._last_source = payload.source
            symbols.add(record.symbol)
            last_timestamp = record.timestamp

            session.add(
                TickEntity(
                    id=record.id,
                    source=record.source,
                    symbol=record.symbol,
                    timestamp=record.timestamp,
                    received_at=record.received_at,
                    bid=record.bid,
                    ask=record.ask,
                    last=record.last,
                    volume=record.volume,
                    spread=record.spread,
                    side=record.side,
                    flags=record.flags,
                    metadata_json=record.metadata,
                )
            )

            if record.bid is not None or record.ask is not None:
                session.add(
                    QuoteTickEntity(
                        id=record.id,
                        source=record.source,
                        symbol=record.symbol,
                        timestamp=record.timestamp,
                        received_at=record.received_at,
                        bid=record.bid,
                        ask=record.ask,
                        spread=record.spread,
                        spread_in_ticks=(
                            round((record.spread or 0.0) / tick_size, 10)
                            if record.spread is not None and tick_size not in (None, 0.0)
                            else None
                        ),
                        flags=record.flags,
                        metadata_json=record.metadata,
                    )
                )

            if record.last is not None:
                session.add(
                    TradeTickEntity(
                        id=record.id,
                        source=record.source,
                        symbol=record.symbol,
                        timestamp=record.timestamp,
                        received_at=record.received_at,
                        price=record.last,
                        volume=record.volume,
                        side=record.side,
                        aggressor_side=(record.side if record.side != "unknown" else None),
                        flags=record.flags,
                        metadata_json=record.metadata,
                    )
                )

            if record.symbol not in metadata_symbols_seen:
                self._upsert_instrument_metadata(
                    session=session,
                    symbol=record.symbol,
                    source=record.source,
                    metadata=record.metadata,
                )
                metadata_symbols_seen.add(record.symbol)

        session.commit()

        return TickIngestResponse(
            accepted=len(payload.ticks),
            symbols=sorted(symbols),
            last_timestamp=last_timestamp,
        )

    def ingest_book_snapshots(
        self,
        payload: BookSnapshotIngestRequest,
        session: Session,
    ) -> BookSnapshotIngestResponse:
        symbols: set[str] = set()
        last_timestamp = None

        for snapshot in payload.snapshots:
            snapshot_id = str(uuid4())
            symbol = snapshot.symbol.upper()
            spread = None
            if snapshot.best_bid is not None and snapshot.best_ask is not None:
                spread = round(snapshot.best_ask - snapshot.best_bid, 10)

            session.add(
                BookSnapshotEntity(
                    id=snapshot_id,
                    source=payload.source,
                    symbol=symbol,
                    timestamp=snapshot.timestamp,
                    received_at=datetime.now(timezone.utc),
                    best_bid=snapshot.best_bid,
                    best_ask=snapshot.best_ask,
                    spread=spread,
                    depth_levels=len(snapshot.levels),
                    is_incremental=snapshot.is_incremental,
                    metadata_json=snapshot.metadata,
                )
            )

            for level in snapshot.levels:
                session.add(
                    BookSnapshotLevelEntity(
                        id=str(uuid4()),
                        snapshot_id=snapshot_id,
                        symbol=symbol,
                        side=level.side,
                        level_index=level.level_index,
                        price=level.price,
                        volume=level.volume,
                        order_count=level.order_count,
                        metadata_json=level.metadata,
                    )
                )

            symbols.add(symbol)
            last_timestamp = snapshot.timestamp

        session.commit()
        return BookSnapshotIngestResponse(
            accepted=len(payload.snapshots),
            symbols=sorted(symbols),
            last_timestamp=last_timestamp,
        )

    def stats(self, session: Session) -> TickCollectionStats:
        tracked_symbols = sorted({tick.symbol for tick in self._ticks})
        last_tick_at = self._ticks[-1].timestamp if self._ticks else None
        persisted_ticks = session.scalar(select(func.count()).select_from(TickEntity)) or 0
        persisted_ticks_with_last = (
            session.scalar(
                select(func.count()).select_from(TickEntity).where(TickEntity.last.is_not(None))
            )
            or 0
        )
        return TickCollectionStats(
            total_ticks=len(self._ticks),
            persisted_ticks=persisted_ticks,
            persisted_ticks_with_last=persisted_ticks_with_last,
            tracked_symbols=tracked_symbols,
            last_tick_at=last_tick_at,
            last_source=self._last_source,
            capture_mode="push-api",
            buffer_size=self.max_buffer_size,
            storage_backend="postgresql",
        )

    def recent(self, session: Session, limit: int = 50) -> list[TickRecord]:
        safe_limit = max(1, min(limit, self.max_buffer_size))
        query = (
            select(TickEntity)
            .order_by(TickEntity.timestamp.desc(), TickEntity.received_at.desc())
            .limit(safe_limit)
        )
        rows = session.scalars(query).all()
        return self._classify_ticks([self._tick_record_from_entity(row) for row in reversed(rows)])

    def config(self) -> TickCollectionConfig:
        return TickCollectionConfig(
            provider="MetaTrader bridge",
            ingestion_mode="HTTP batch ingest",
            database_url=get_database_url(),
            supported_sources=["metatrader", "manual", "replay"],
            expected_fields=["symbol", "timestamp", "bid", "ask", "last", "volume", "side"],
            notes=[
                "A coleta inicial foi estruturada para receber ticks por POST.",
                "Os ticks agora sao persistidos em PostgreSQL e mantidos em buffer curto na memoria.",
                "A estrutura primaria inclui quote ticks, trade ticks, metadata do instrumento e book.",
            ],
        )

    def history(
        self,
        session: Session,
        *,
        symbol: str | None = None,
        source: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> TickHistoryResponse:
        safe_limit = max(1, min(limit, 500))
        safe_offset = max(0, offset)

        base_query = select(TickEntity)
        count_query = select(func.count()).select_from(TickEntity)

        if symbol:
            normalized_symbol = symbol.upper()
            base_query = base_query.where(TickEntity.symbol == normalized_symbol)
            count_query = count_query.where(TickEntity.symbol == normalized_symbol)

        if source:
            base_query = base_query.where(TickEntity.source == source)
            count_query = count_query.where(TickEntity.source == source)

        if start_at:
            base_query = base_query.where(TickEntity.timestamp >= start_at)
            count_query = count_query.where(TickEntity.timestamp >= start_at)

        if end_at:
            base_query = base_query.where(TickEntity.timestamp <= end_at)
            count_query = count_query.where(TickEntity.timestamp <= end_at)

        total = session.scalar(count_query) or 0
        rows = session.scalars(
            base_query
            .order_by(TickEntity.timestamp.desc(), TickEntity.received_at.desc())
            .offset(safe_offset)
            .limit(safe_limit)
        ).all()

        return TickHistoryResponse(
            items=self._classify_ticks([self._tick_record_from_entity(row) for row in reversed(rows)]),
            total=total,
            limit=safe_limit,
            offset=safe_offset,
        )

    def instrument_metadata(self, session: Session, symbol: str | None = None) -> list[InstrumentMetadata]:
        query = select(InstrumentMetadataEntity).order_by(InstrumentMetadataEntity.symbol.asc())
        if symbol:
            query = query.where(InstrumentMetadataEntity.symbol == symbol.upper())

        rows = session.scalars(query).all()
        return [
            InstrumentMetadata(
                symbol=row.symbol,
                source=row.source,  # type: ignore[arg-type]
                updated_at=row.updated_at,
                asset_class=row.asset_class,
                venue=row.venue,
                digits=row.digits,
                point=row.point,
                tick_size=row.tick_size,
                tick_value=row.tick_value,
                contract_size=row.contract_size,
                volume_min=row.volume_min,
                volume_max=row.volume_max,
                volume_step=row.volume_step,
                currency_base=row.currency_base,
                currency_profit=row.currency_profit,
                currency_margin=row.currency_margin,
                expiration=row.expiration,
                metadata=row.metadata_json,
            )
            for row in rows
        ]

    def recent_book_snapshots(self, session: Session, symbol: str | None = None, limit: int = 20) -> list[BookSnapshotRecord]:
        safe_limit = max(1, min(limit, 100))
        query = select(BookSnapshotEntity).order_by(
            BookSnapshotEntity.timestamp.desc(),
            BookSnapshotEntity.received_at.desc(),
        )
        if symbol:
            query = query.where(BookSnapshotEntity.symbol == symbol.upper())
        snapshots = session.scalars(query.limit(safe_limit)).all()

        results: list[BookSnapshotRecord] = []
        for snapshot in reversed(snapshots):
            levels = session.scalars(
                select(BookSnapshotLevelEntity)
                .where(BookSnapshotLevelEntity.snapshot_id == snapshot.id)
                .order_by(
                    BookSnapshotLevelEntity.side.asc(),
                    BookSnapshotLevelEntity.level_index.asc(),
                )
            ).all()
            results.append(
                BookSnapshotRecord(
                    id=snapshot.id,
                    source=snapshot.source,  # type: ignore[arg-type]
                    symbol=snapshot.symbol,
                    timestamp=snapshot.timestamp,
                    received_at=snapshot.received_at,
                    best_bid=snapshot.best_bid,
                    best_ask=snapshot.best_ask,
                    spread=snapshot.spread,
                    depth_levels=snapshot.depth_levels,
                    is_incremental=snapshot.is_incremental,
                    metadata=snapshot.metadata_json,
                    levels=[
                        BookLevelInput(
                            side=level.side,  # type: ignore[arg-type]
                            level_index=level.level_index,
                            price=level.price,
                            volume=level.volume,
                            order_count=level.order_count,
                            metadata=level.metadata_json,
                        )
                        for level in levels
                    ],
                )
            )
        return results

    def primary_data_coverage(self, session: Session) -> PrimaryDataCoverage:
        return PrimaryDataCoverage(
            quote_ticks=session.scalar(select(func.count()).select_from(QuoteTickEntity)) or 0,
            trade_ticks=session.scalar(select(func.count()).select_from(TradeTickEntity)) or 0,
            book_snapshots=session.scalar(select(func.count()).select_from(BookSnapshotEntity)) or 0,
            book_events=session.scalar(select(func.count()).select_from(BookEventEntity)) or 0,
            instruments=session.scalar(select(func.count()).select_from(InstrumentMetadataEntity)) or 0,
            ticks_with_last=session.scalar(
                select(func.count()).select_from(TickEntity).where(TickEntity.last.is_not(None))
            )
            or 0,
            notes=[
                "Quote ticks ja estao sendo preenchidos a partir do bridge do MetaTrader.",
                "Trade ticks dependem do feed enviar last/preco do negocio.",
                "Book snapshots e book events dependem de captura especifica de profundidade.",
            ],
        )

    def primary_event_taxonomy(self) -> EventTaxonomyResponse:
        total_events = sum(
            len(category.items)
            for group in PRIMARY_EVENT_GROUPS
            for category in group.categories
        )
        return EventTaxonomyResponse(total_events=total_events, groups=PRIMARY_EVENT_GROUPS)

    def live_event_summary(
        self,
        session: Session,
        *,
        symbol: str | None = None,
        window_size: int = 50,
    ) -> LiveEventSummaryResponse:
        safe_window = max(10, min(window_size, 200))
        query = select(TickEntity)
        if symbol:
            query = query.where(TickEntity.symbol == symbol.upper())

        rows = session.scalars(
            query.order_by(TickEntity.timestamp.desc(), TickEntity.received_at.desc()).limit(safe_window)
        ).all()
        classified = self._classify_ticks([self._tick_record_from_entity(row) for row in reversed(rows)])
        counter: Counter[str] = Counter()
        last_seen: dict[str, datetime] = {}

        for record in classified:
            event_ids = self._dedupe(
                ["tick_received", record.primary_event_type, *record.primary_event_flags]
            )
            for event_id in event_ids:
                counter[event_id] += 1
                last_seen[event_id] = record.timestamp

        latest_tick_at = classified[-1].timestamp if classified else None
        active_symbol = symbol.upper() if symbol else (classified[-1].symbol if classified else None)

        return LiveEventSummaryResponse(
            symbol=active_symbol,
            window_size=safe_window,
            latest_tick_at=latest_tick_at,
            event_counts=[
                LiveEventCount(
                    event_id=event_id,
                    count=count,
                    last_seen_at=last_seen.get(event_id),
                )
                for event_id, count in counter.most_common()
            ],
            latest_events=list(reversed(classified[-10:])),
        )

    def event_window_matrix(
        self,
        session: Session,
        *,
        symbol: str | None = None,
    ) -> EventWindowMatrixResponse:
        latest_query = select(TickEntity)
        if symbol:
            latest_query = latest_query.where(TickEntity.symbol == symbol.upper())

        latest_row = session.scalars(
            latest_query.order_by(TickEntity.timestamp.desc(), TickEntity.received_at.desc()).limit(1)
        ).first()

        resolved_symbol = symbol.upper() if symbol else (latest_row.symbol if latest_row else None)
        reference_tick_at = latest_row.timestamp if latest_row else None

        taxonomy_items = self._taxonomy_item_map()
        rows_by_event: dict[str, EventWindowMatrixRow] = {
            event_id: EventWindowMatrixRow(
                event_id=event_id,
                title=item.title,
                description=item.description,
                availability=item.availability,
                rank=self._event_rank(event_id),
            )
            for event_id, item in taxonomy_items.items()
        }

        buffered_ticks = self._buffer_ticks_for_symbol(resolved_symbol) if resolved_symbol else []
        if buffered_ticks:
            buffered_reference = buffered_ticks[-1].timestamp
            buffered_cutoff = buffered_reference - timedelta(hours=1)
            classified = self._classify_ticks(
                [tick for tick in buffered_ticks if tick.timestamp >= buffered_cutoff]
            )
            return EventWindowMatrixResponse(
                symbol=resolved_symbol,
                reference_tick_at=buffered_reference,
                rows=self._matrix_rows_from_classified(rows_by_event, classified, buffered_reference),
            )

        if latest_row is None or reference_tick_at is None or resolved_symbol is None:
            return EventWindowMatrixResponse(
                symbol=resolved_symbol,
                reference_tick_at=reference_tick_at,
                rows=self._sorted_event_rows(rows_by_event),
            )

        cutoff = reference_tick_at - timedelta(hours=1)
        window_rows = session.scalars(
            select(TickEntity)
            .where(TickEntity.symbol == resolved_symbol)
            .where(TickEntity.timestamp >= cutoff)
            .where(TickEntity.timestamp <= reference_tick_at)
            .order_by(TickEntity.timestamp.asc(), TickEntity.received_at.asc())
        ).all()

        classified = self._classify_ticks([self._tick_record_from_entity(row) for row in window_rows])
        for record in classified:
            age = reference_tick_at - record.timestamp
            if age < timedelta(0):
                continue

            event_ids = self._dedupe(
                ["tick_received", record.primary_event_type, *record.primary_event_flags]
            )
            for event_id in event_ids:
                row = rows_by_event.get(event_id)
                if row is None:
                    continue
                self._accumulate_window_counts(row, age)

        return EventWindowMatrixResponse(
            symbol=resolved_symbol,
            reference_tick_at=reference_tick_at,
            rows=self._sorted_event_rows(rows_by_event),
        )

    def _upsert_instrument_metadata(
        self,
        *,
        session: Session,
        symbol: str,
        source: str,
        metadata: dict[str, str | int | float | bool | None],
    ) -> None:
        current = session.get(InstrumentMetadataEntity, symbol)
        payload = {
            "source": source,
            "updated_at": datetime.now(timezone.utc),
            "asset_class": self._metadata_str(metadata, "asset_class"),
            "venue": self._metadata_str(metadata, "venue"),
            "digits": self._metadata_int(metadata, "digits"),
            "point": self._metadata_float(metadata, "point"),
            "tick_size": self._metadata_float(metadata, "tick_size"),
            "tick_value": self._metadata_float(metadata, "tick_value"),
            "contract_size": self._metadata_float(metadata, "contract_size"),
            "volume_min": self._metadata_float(metadata, "volume_min"),
            "volume_max": self._metadata_float(metadata, "volume_max"),
            "volume_step": self._metadata_float(metadata, "volume_step"),
            "currency_base": self._metadata_str(metadata, "currency_base"),
            "currency_profit": self._metadata_str(metadata, "currency_profit"),
            "currency_margin": self._metadata_str(metadata, "currency_margin"),
            "expiration": self._metadata_str(metadata, "expiration"),
            "metadata_json": metadata,
        }

        if current is None:
            session.add(InstrumentMetadataEntity(symbol=symbol, **payload))
            return

        for key, value in payload.items():
            setattr(current, key, value)

    @staticmethod
    def _metadata_str(
        metadata: dict[str, str | int | float | bool | None],
        key: str,
    ) -> str | None:
        value = metadata.get(key)
        return value if isinstance(value, str) else None

    @staticmethod
    def _metadata_int(
        metadata: dict[str, str | int | float | bool | None],
        key: str,
    ) -> int | None:
        value = metadata.get(key)
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return int(value)
        return None

    @staticmethod
    def _metadata_float(
        metadata: dict[str, str | int | float | bool | None],
        key: str,
    ) -> float | None:
        value = metadata.get(key)
        if isinstance(value, bool):
            return None
        if isinstance(value, int | float):
            return float(value)
        return None

    @staticmethod
    def _tick_record_from_entity(row: TickEntity) -> TickRecord:
        return TickRecord(
            id=row.id,
            source=row.source,  # type: ignore[arg-type]
            symbol=row.symbol,
            timestamp=row.timestamp,
            received_at=row.received_at,
            bid=row.bid,
            ask=row.ask,
            last=row.last,
            volume=row.volume,
            spread=row.spread,
            side=row.side,  # type: ignore[arg-type]
            flags=row.flags,
            metadata=row.metadata_json,
        )

    def _classify_ticks(self, ticks: list[TickRecord]) -> list[TickRecord]:
        previous_by_symbol: dict[str, TickRecord] = {}
        classified: list[TickRecord] = []

        for tick in ticks:
            previous = previous_by_symbol.get(tick.symbol)
            changed_fields: list[str] = []
            flags: list[str] = ["tick_received"]

            if tick.bid is not None or tick.ask is not None:
                if tick.last is not None:
                    flags.append("quote_and_trade")
                else:
                    flags.append("quote_only")
            elif tick.last is not None:
                flags.append("trade_only")

            if tick.last is not None:
                flags.append("trade_executed")

            if previous is not None:
                if tick.bid != previous.bid:
                    changed_fields.append("bid")
                    flags.append("bid_changed")
                    if tick.bid is not None and previous.bid is not None:
                        flags.append("bid_up" if tick.bid > previous.bid else "bid_down")

                if tick.ask != previous.ask:
                    changed_fields.append("ask")
                    flags.append("ask_changed")
                    if tick.ask is not None and previous.ask is not None:
                        flags.append("ask_up" if tick.ask > previous.ask else "ask_down")

                if tick.last != previous.last:
                    changed_fields.append("last")
                    if tick.last is not None:
                        flags.append("last_changed")

                if tick.volume != previous.volume:
                    changed_fields.append("volume")
                    flags.append("volume_changed")

                if tick.spread != previous.spread:
                    changed_fields.append("spread")
                    flags.append("spread_changed")
                    if tick.spread is not None and previous.spread is not None:
                        if tick.spread > previous.spread:
                            flags.append("spread_widened")
                        elif tick.spread < previous.spread:
                            flags.append("spread_narrowed")

                if tick.timestamp.replace(microsecond=0) == previous.timestamp.replace(microsecond=0):
                    flags.append("same_second_multiple_ticks")

                if not changed_fields:
                    flags.append("no_visible_price_change")
                    flags.append("duplicate_tick_like")

                previous_reference_price = self._reference_price(previous)
                current_reference_price = self._reference_price(tick)
                if (
                    previous_reference_price is not None
                    and current_reference_price is not None
                    and current_reference_price != previous_reference_price
                ):
                    flags.append(
                        "price_up"
                        if current_reference_price > previous_reference_price
                        else "price_down"
                    )

            if "bid_changed" in flags and "ask_changed" in flags:
                flags.append("bid_ask_changed")

            if tick.last is not None and tick.bid is not None and tick.last == tick.bid:
                flags.append("trade_at_bid")
            if tick.last is not None and tick.ask is not None and tick.last == tick.ask:
                flags.append("trade_at_ask")
            if (
                tick.last is not None
                and tick.bid is not None
                and tick.ask is not None
                and tick.bid < tick.last < tick.ask
            ):
                flags.append("trade_inside_spread")

            primary_event_type = self._pick_primary_event(flags)

            classified_tick = tick.model_copy(
                update={
                    "changed_fields": changed_fields,
                    "primary_event_type": primary_event_type,
                    "primary_event_flags": self._dedupe(flags),
                }
            )
            classified.append(classified_tick)
            previous_by_symbol[tick.symbol] = classified_tick

        return classified

    @staticmethod
    def _reference_price(tick: TickRecord) -> float | None:
        if tick.last is not None:
            return tick.last
        if tick.bid is not None and tick.ask is not None:
            return (tick.bid + tick.ask) / 2
        if tick.bid is not None:
            return tick.bid
        if tick.ask is not None:
            return tick.ask
        return None

    @staticmethod
    def _pick_primary_event(flags: list[str]) -> str:
        priority = [
            "bid_ask_changed",
            "bid_changed",
            "ask_changed",
            "spread_widened",
            "spread_narrowed",
            "spread_changed",
            "last_changed",
            "trade_at_bid",
            "trade_at_ask",
            "trade_inside_spread",
            "quote_and_trade",
            "quote_only",
            "trade_only",
            "no_visible_price_change",
            "tick_received",
        ]
        for item in priority:
            if item in flags:
                return item
        return "tick_received"

    @staticmethod
    def _dedupe(items: list[str]) -> list[str]:
        seen: set[str] = set()
        ordered: list[str] = []
        for item in items:
            if item not in seen:
                seen.add(item)
                ordered.append(item)
        return ordered

    @staticmethod
    def _accumulate_window_counts(row: EventWindowMatrixRow, age: timedelta) -> None:
        if age <= timedelta(seconds=30):
            row.count_30s += 1
        if age <= timedelta(minutes=1):
            row.count_1m += 1
        if age <= timedelta(minutes=3):
            row.count_3m += 1
        if age <= timedelta(minutes=5):
            row.count_5m += 1
        if age <= timedelta(minutes=10):
            row.count_10m += 1
        if age <= timedelta(minutes=15):
            row.count_15m += 1
        if age <= timedelta(minutes=30):
            row.count_30m += 1
        if age <= timedelta(hours=1):
            row.count_1h += 1

    @staticmethod
    def _sorted_event_rows(rows_by_event: dict[str, EventWindowMatrixRow]) -> list[EventWindowMatrixRow]:
        return sorted(rows_by_event.values(), key=lambda row: (row.rank, row.title.lower()))

    @staticmethod
    def _taxonomy_item_map():
        return {
            item.event_id: item
            for group in PRIMARY_EVENT_GROUPS
            for category in group.categories
            for item in category.items
        }

    @staticmethod
    def _event_rank(event_id: str) -> int:
        try:
            return EVENT_RELEVANCE_ORDER.index(event_id) + 1
        except ValueError:
            return len(EVENT_RELEVANCE_ORDER) + 100

    def _buffer_ticks_for_symbol(self, symbol: str | None) -> list[TickRecord]:
        if symbol is None:
            return list(self._ticks)
        normalized_symbol = symbol.upper()
        return [tick for tick in self._ticks if tick.symbol == normalized_symbol]

    def _matrix_rows_from_classified(
        self,
        rows_by_event: dict[str, EventWindowMatrixRow],
        classified: list[TickRecord],
        reference_tick_at: datetime,
    ) -> list[EventWindowMatrixRow]:
        for record in classified:
            age = reference_tick_at - record.timestamp
            if age < timedelta(0):
                continue

            event_ids = self._dedupe(
                ["tick_received", record.primary_event_type, *record.primary_event_flags]
            )
            for event_id in event_ids:
                row = rows_by_event.get(event_id)
                if row is not None:
                    self._accumulate_window_counts(row, age)

        return self._sorted_event_rows(rows_by_event)


tick_collection_service = TickCollectionService(max_buffer_size=get_tick_buffer_size())
