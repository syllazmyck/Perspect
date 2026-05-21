# Perspect Backend (Python)

## Requisitos
- Python 3.11+

## Docker
Para subir pelo compose da raiz:

```bash
docker compose up --build backend
```

## Setup
```bash
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Acesse: `http://localhost:8000/docs`
