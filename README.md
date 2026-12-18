# AI InvoiceFlow

Production-oriented MVP for generating PO, DO, and invoice drafts with FastAPI and React.

## Stack

- FastAPI, SQLAlchemy 2, Alembic, PostgreSQL
- React, TypeScript, Vite
- Redis-ready Docker Compose topology
- Feature-flagged deterministic AI adapter

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev]
Copy-Item .env.example .env
docker compose up --build
```

API: http://localhost:8000/docs  
Frontend: http://localhost:5173  
Health: http://localhost:8000/health

## Database migration

```powershell
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

Send `X-Organization-ID: 1` with API requests for tenant scoping.

## Test

```powershell
pytest
cd frontend
npm install
npm run build
```
