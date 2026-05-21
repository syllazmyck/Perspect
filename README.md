# Perspect

Monorepo com:
- `frontend/` Angular
- `backend/` Python (FastAPI)
- `metatrader/` ponte inicial MT5 -> backend

## Rodando com Docker
Na raiz do projeto:

```bash
docker compose up --build
```

Servicos:
- Frontend: `http://localhost:4200`
- Backend: `http://localhost:8000`
- PostgreSQL: `localhost:5433`
- Docs da API: `http://localhost:8000/docs`

Observacoes:
- O frontend usa `proxy.conf.docker.json` dentro do container para encaminhar `/api/*` ao servico `backend`.
- O compose foi montado para desenvolvimento, com volume local e recarga automatica.
- O backend persiste ticks no PostgreSQL com `DATABASE_URL=postgresql+psycopg://perspect:perspect@postgres:5432/perspect`.

## Rodando sem Docker
Backend:

```bash
cd backend
set DATABASE_URL=postgresql+psycopg://perspect:perspect@localhost:5433/perspect
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend:

```bash
cd frontend
npm start
```
