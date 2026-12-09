# JOBWITH EZY1

**An Intelligent Global Career, Recruitment, Verification & Skill Development Platform.**

Phase 1 delivers the normalized relational architecture, multi-role authentication & RBAC, privacy/consent controls, Docker & CI configuration, and full 24-sheet ingestion of `international_tech_opportunities_cumulative_batch_04.xlsx` (1,390 discovery leads), paired with an interactive Next.js frontend and matching/optimization APIs.

## Documentation
- [System Architecture](docs/ARCHITECTURE.md)
- [Database Schema & ER Diagram](docs/DATABASE_SCHEMA.md)
- [Phased Implementation Plan](docs/IMPLEMENTATION_PLAN.md)
- [Security & Privacy](docs/SECURITY_AND_PRIVACY.md)
- [Technical Decision Log & Limitations](docs/TECHNICAL_DECISION_LOG.md)

## Quick Start (Local Development)

### 1. Backend (FastAPI + SQLite/Postgres)
```powershell
cd backend
uvicorn app.main:app --reload --port 8000
```
On first boot, `db_migrate.py` creates the normalized Phase 1 schema and `importer.py` ingests all 24 workbook sheets.
Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

### 2. Frontend (Next.js 15 + TypeScript + Tailwind)
```powershell
cd frontend
npm run dev
```
Open `http://localhost:3000`.

## Quick Start (Docker Compose with PostgreSQL + pgvector & Redis)
```powershell
cp .env.example .env
docker compose up --build
```

## Automated Verification
```powershell
python -m pytest backend/tests/test_api.py -v
cd frontend; npm run build
```
