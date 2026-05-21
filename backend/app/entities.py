from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TickEntity(Base):
    __tablename__ = "market_ticks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    bid: Mapped[float | None] = mapped_column(Float)
    ask: Mapped[float | None] = mapped_column(Float)
    last: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float)
    spread: Mapped[float | None] = mapped_column(Float)
    side: Mapped[str] = mapped_column(String(16), index=True)
    flags: Mapped[list[str]] = mapped_column(JSONB)
    metadata_json: Mapped[dict[str, str | int | float | bool | None]] = mapped_column(JSONB)


class QuoteTickEntity(Base):
    __tablename__ = "quote_ticks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    bid: Mapped[float | None] = mapped_column(Float)
    ask: Mapped[float | None] = mapped_column(Float)
    spread: Mapped[float | None] = mapped_column(Float)
    spread_in_ticks: Mapped[float | None] = mapped_column(Float)
    flags: Mapped[list[str]] = mapped_column(JSONB)
    metadata_json: Mapped[dict[str, str | int | float | bool | None]] = mapped_column(JSONB)


class TradeTickEntity(Base):
    __tablename__ = "trade_ticks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    price: Mapped[float] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float)
    side: Mapped[str] = mapped_column(String(16), index=True)
    aggressor_side: Mapped[str | None] = mapped_column(String(16), index=True)
    flags: Mapped[list[str]] = mapped_column(JSONB)
    metadata_json: Mapped[dict[str, str | int | float | bool | None]] = mapped_column(JSONB)


class InstrumentMetadataEntity(Base):
    __tablename__ = "instrument_metadata"

    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    asset_class: Mapped[str | None] = mapped_column(String(32))
    venue: Mapped[str | None] = mapped_column(String(64))
    digits: Mapped[int | None] = mapped_column(Integer)
    point: Mapped[float | None] = mapped_column(Float)
    tick_size: Mapped[float | None] = mapped_column(Float)
    tick_value: Mapped[float | None] = mapped_column(Float)
    contract_size: Mapped[float | None] = mapped_column(Float)
    volume_min: Mapped[float | None] = mapped_column(Float)
    volume_max: Mapped[float | None] = mapped_column(Float)
    volume_step: Mapped[float | None] = mapped_column(Float)
    currency_base: Mapped[str | None] = mapped_column(String(16))
    currency_profit: Mapped[str | None] = mapped_column(String(16))
    currency_margin: Mapped[str | None] = mapped_column(String(16))
    expiration: Mapped[str | None] = mapped_column(String(64))
    metadata_json: Mapped[dict[str, str | int | float | bool | None]] = mapped_column(JSONB)


class BookSnapshotEntity(Base):
    __tablename__ = "book_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    best_bid: Mapped[float | None] = mapped_column(Float)
    best_ask: Mapped[float | None] = mapped_column(Float)
    spread: Mapped[float | None] = mapped_column(Float)
    depth_levels: Mapped[int] = mapped_column(Integer, default=0)
    is_incremental: Mapped[bool] = mapped_column(Boolean, default=False)
    metadata_json: Mapped[dict[str, str | int | float | bool | None]] = mapped_column(JSONB)


class BookSnapshotLevelEntity(Base):
    __tablename__ = "book_snapshot_levels"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("book_snapshots.id", ondelete="CASCADE"),
        index=True,
    )
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(16), index=True)
    level_index: Mapped[int] = mapped_column(Integer)
    price: Mapped[float] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float)
    order_count: Mapped[int | None] = mapped_column(Integer)
    metadata_json: Mapped[dict[str, str | int | float | bool | None]] = mapped_column(JSONB)


class BookEventEntity(Base):
    __tablename__ = "book_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    action: Mapped[str | None] = mapped_column(String(32), index=True)
    side: Mapped[str | None] = mapped_column(String(16), index=True)
    level_index: Mapped[int | None] = mapped_column(Integer)
    price: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float)
    order_count: Mapped[int | None] = mapped_column(Integer)
    raw_payload: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict[str, str | int | float | bool | None]] = mapped_column(JSONB)
