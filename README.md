# Intake

Intake is a planned client onboarding and document review platform for a fictional consultancy. This repository currently contains **Phase 1: Project Foundation** only. Application records, uploads, review workflows, search, assistant generation, MCP tools and sample data are not implemented yet.

## Current features

- React/TypeScript/Vite frontend shell with Tailwind CSS, a shadcn/ui configuration and TanStack Query provider.
- FastAPI/Pydantic backend with a database-backed `GET /health` endpoint.
- PostgreSQL 17 with pgvector 0.8.7, SQLAlchemy and Alembic extension migration.
- Docker Compose for the three services needed now: web, API and database.

The shell deliberately shows no inactive application controls. No OpenAI key is needed.

## Requirements and quick start

Install Docker Desktop with Compose. From this directory:

```sh
cp .env.example .env
docker compose up --build -d
docker compose exec api alembic upgrade head
curl http://localhost:8000/health
```

Open <http://localhost:5173> for the frontend and <http://localhost:8000/docs> for the API documentation. The health response should be `{"status":"ok","database":"connected"}`. Inspect service logs with `docker compose logs -f`. Stop with `docker compose down`. The demo database password in `.env.example` is for local use only; change it before exposing any service beyond your machine.

The database port is bound to localhost. The web and API ports are also bound to localhost in Compose.

## Local development without Compose builds

Compose remains the easiest way to run PostgreSQL. With the database running, use Python 3.10+ and Node 22+:

```sh
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/alembic upgrade head
DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/uvicorn app.main:app --reload
```

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Run checks:

```sh
cd backend && .venv/bin/pytest -q && .venv/bin/ruff check .
cd frontend && npm run typecheck && npm run build
```

## Environment variables

| Variable | Purpose | Phase 1 default |
| --- | --- | --- |
| `POSTGRES_DB` | Database name | `intake` |
| `POSTGRES_USER` | Database role | `intake` |
| `POSTGRES_PASSWORD` | Local database password | `local_demo_only` |
| `DATABASE_URL` | API/Alembic SQLAlchemy URL from inside Compose | `postgresql+psycopg://intake:local_demo_only@db:5432/intake` |
| `VITE_API_URL` | Browser API origin for future screens | `http://localhost:8000` |

The current frontend does not call the API. Future phases will add authentication, and CORS/cookie settings will be reviewed then.

## Architecture

Solid arrows and nodes are implemented. Dashed arrows and parenthesized nodes are planned for later phases.

```mermaid
flowchart LR
  B[Browser] -->|HTTP| W[React web]
  B -->|REST, later| A[FastAPI API]
  W -.->|REST, later| A
  A -->|SQLAlchemy| D[(PostgreSQL + pgvector)]
  A -.->|shared services| S([Domain services, planned])
  S -.->|tools| M([MCP server, planned])
  S -.->|jobs| R([Redis, planned])
  R -.->|queue| Q([RQ worker, planned])
  Q -.->|files| F([Private storage, planned])
  A -.->|optional generation/embeddings| O([Model provider, planned])
```

FastAPI will own authentication, REST APIs, assistant orchestration and MCP client access. Domain services will own workflow rules and be shared by the API, MCP server and worker. The current migration only enables pgvector; entity tables begin in Phase 2.

## Structure

- `frontend/`: Vite app, design shell and npm lockfile.
- `backend/app/`: FastAPI app and database connection.
- `backend/alembic/`: migration environment and pgvector baseline.
- `backend/requirements.lock`: pinned Python environment.
- `DESIGN.md`: UI direction and current design decisions.
- `PHASES.md`: approval status, criteria, checks and limitations.

## Current limitations

There are no login accounts or client records yet. The health endpoint is an operational check, not an authentication or product endpoint. Docker, browser and database verification results are recorded in `PHASES.md` after each phase.

## Dependency references

The setup follows the current [shadcn/ui Vite guide](https://ui.shadcn.com/docs/installation/vite), [Tailwind Vite guide](https://tailwindcss.com/docs/installation/using-vite), and [pgvector Docker instructions](https://github.com/pgvector/pgvector#docker).
