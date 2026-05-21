from collections.abc import Generator
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI, Query
from sqlalchemy.orm import Session

from app.database import Base, engine, get_session
from app.models import (
    BookSnapshotIngestRequest,
    BookSnapshotIngestResponse,
    BookSnapshotRecord,
    EventTaxonomyResponse,
    EventWindowMatrixResponse,
    InstrumentMetadata,
    LiveEventSummaryResponse,
    PrimaryDataCoverage,
    TickHistoryResponse,
    TickIngestRequest,
    TickIngestResponse,
    TickRecord,
)
from app.services import tick_collection_service


@asynccontextmanager
async def lifespan(_: FastAPI) -> Generator[None, None, None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Perspect API", lifespan=lifespan)

MARKET_FOCUS = {
    "symbol": "WIN",
    "name": "Mini Indice",
    "session": "RTH Brasil",
    "objective": "Mapear os eventos que movimentam o fluxo e organizar sinais observaveis.",
}

EVENT_TYPES = [
    {
        "id": "trade",
        "name": "Negocio executado",
        "description": "Registro de trades efetivamente fechados no mercado.",
        "priority": "alta",
    },
    {
        "id": "book_change",
        "name": "Mudanca no book",
        "description": "Alteracoes de bid e ask que mudam o equilibrio de liquidez.",
        "priority": "alta",
    },
    {
        "id": "cancel",
        "name": "Cancelamento de ordem",
        "description": "Remocao de liquidez que altera o contexto de absorcao e defesa.",
        "priority": "media",
    },
    {
        "id": "modify",
        "name": "Modificacao de ordem",
        "description": "Reposicionamento de participantes antes da execucao ou retirada.",
        "priority": "media",
    },
    {
        "id": "partial_fill",
        "name": "Execucao parcial",
        "description": "Sinal de consumo gradual de liquidez em um preco relevante.",
        "priority": "media",
    },
    {
        "id": "auction",
        "name": "Eventos de leilao",
        "description": "Mudancas de estado que afetam abertura, fechamento e intervencoes.",
        "priority": "baixa",
    },
]

RESEARCH_STEPS = [
    {
        "title": "Catalogar eventos",
        "status": "em andamento",
        "detail": "Separar eventos em trades, quotes, mudancas de book e eventos sinteticos.",
    },
    {
        "title": "Definir leitura de contexto",
        "status": "proximo",
        "detail": "Relacionar agressao, defesa, cancelamento e reposicionamento por nivel.",
    },
    {
        "title": "Preparar coleta",
        "status": "em andamento",
        "detail": "Estruturar payloads, buffer e endpoints para testes com dados reais.",
    },
]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/overview")
def overview() -> dict[str, object]:
    return {
        "project": "Perspect",
        "tagline": "Leitura de fluxo para eventos que movimentam o mini indice.",
        "marketFocus": MARKET_FOCUS,
        "eventTypes": EVENT_TYPES,
        "researchSteps": RESEARCH_STEPS,
        "stats": {
            "trackedEvents": len(EVENT_TYPES),
            "highPriorityEvents": sum(1 for item in EVENT_TYPES if item["priority"] == "alta"),
            "nextMilestone": "Conectar o emissor de ticks do MetaTrader ao pipeline de ingestao.",
        },
    }


@app.get("/collection/config")
def collection_config() -> dict[str, object]:
    return tick_collection_service.config().model_dump()


@app.get("/collection/coverage", response_model=PrimaryDataCoverage)
def collection_coverage(session: Session = Depends(get_session)) -> PrimaryDataCoverage:
    return tick_collection_service.primary_data_coverage(session)


@app.get("/collection/events/taxonomy", response_model=EventTaxonomyResponse)
def collection_event_taxonomy() -> EventTaxonomyResponse:
    return tick_collection_service.primary_event_taxonomy()


@app.get("/collection/events/live", response_model=LiveEventSummaryResponse)
def collection_live_events(
    symbol: str | None = Query(default=None, min_length=1, max_length=32),
    window_size: int = Query(default=50, ge=10, le=200),
    session: Session = Depends(get_session),
) -> LiveEventSummaryResponse:
    return tick_collection_service.live_event_summary(
        session,
        symbol=symbol,
        window_size=window_size,
    )


@app.get("/collection/events/matrix", response_model=EventWindowMatrixResponse)
def collection_event_matrix(
    symbol: str | None = Query(default=None, min_length=1, max_length=32),
    session: Session = Depends(get_session),
) -> EventWindowMatrixResponse:
    return tick_collection_service.event_window_matrix(session, symbol=symbol)


@app.get("/collection/status")
def collection_status(session: Session = Depends(get_session)) -> dict[str, object]:
    return tick_collection_service.stats(session).model_dump()


@app.get("/collection/ticks/recent")
def recent_ticks(
    limit: int = Query(default=50, ge=1, le=500),
    session: Session = Depends(get_session),
) -> list[TickRecord]:
    return tick_collection_service.recent(session, limit=limit)


@app.get("/collection/ticks/history", response_model=TickHistoryResponse)
def tick_history(
    symbol: str | None = Query(default=None, min_length=1, max_length=32),
    source: str | None = Query(default=None),
    start_at: datetime | None = Query(default=None),
    end_at: datetime | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> TickHistoryResponse:
    return tick_collection_service.history(
        session,
        symbol=symbol,
        source=source,
        start_at=start_at,
        end_at=end_at,
        limit=limit,
        offset=offset,
    )


@app.get("/collection/instruments", response_model=list[InstrumentMetadata])
def collection_instruments(
    symbol: str | None = Query(default=None, min_length=1, max_length=32),
    session: Session = Depends(get_session),
) -> list[InstrumentMetadata]:
    return tick_collection_service.instrument_metadata(session, symbol=symbol)


@app.get("/collection/book/recent", response_model=list[BookSnapshotRecord])
def recent_book_snapshots(
    symbol: str | None = Query(default=None, min_length=1, max_length=32),
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> list[BookSnapshotRecord]:
    return tick_collection_service.recent_book_snapshots(session, symbol=symbol, limit=limit)


@app.post("/collection/ticks", response_model=TickIngestResponse)
def ingest_ticks(
    payload: TickIngestRequest,
    session: Session = Depends(get_session),
) -> TickIngestResponse:
    return tick_collection_service.ingest(payload, session)


@app.post("/collection/book/snapshots", response_model=BookSnapshotIngestResponse)
def ingest_book_snapshots(
    payload: BookSnapshotIngestRequest,
    session: Session = Depends(get_session),
) -> BookSnapshotIngestResponse:
    return tick_collection_service.ingest_book_snapshots(payload, session)
