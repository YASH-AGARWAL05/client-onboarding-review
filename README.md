# Intake

Intake is a client onboarding and document review platform for a fictional consultancy. This repository currently contains **Phase 2: Core Onboarding Workflow**. Clients can create and edit drafts; reviewers can begin reviews and request changes. Uploads, document processing, retrieval, assistant generation and MCP tools are planned for later phases.

## Current features

- React/TypeScript/Vite client and reviewer screens with Tailwind CSS, a shadcn/ui Button, TanStack Query and React Router.
- FastAPI/Pydantic REST APIs for login, logout, applications, validation and review transitions.
- Argon2 password hashes, revocable database sessions, HttpOnly cookies, CSRF headers and server-side role/workspace scope.
- PostgreSQL 17 with pgvector 0.8.7, SQLAlchemy and Alembic migrations.
- Explicit, repeatable fictional demo seed with three users and three application scenarios.
- Docker Compose for the three services needed now: web, API and database.

Required documents cannot be uploaded yet. New submissions, resubmissions and approvals are blocked until Phase 3 provides real document checks. The two seeded submitted records are labelled scenario placeholders, not verified documents. No OpenAI key is needed.

## Requirements and quick start

Install Docker Desktop with Compose. From this directory:

```sh
cp .env.example .env
docker compose up --build -d
docker compose exec api alembic upgrade head
docker compose exec -e DEMO_MODE=1 api python -m app.seed
curl http://localhost:8000/health
```

Open <http://localhost:5173> for the frontend and <http://localhost:8000/docs> for the API documentation. The health response should be `{"status":"ok","database":"connected"}`. Inspect service logs with `docker compose logs -f`. Stop with `docker compose down`. The demo database password in `.env.example` is for local use only; change it before exposing any service beyond your machine.

The seed command is intentionally separate from startup. It requires `DEMO_MODE=1`, creates only missing demo rows and can be rerun without resetting existing records. The source records are in `backend/data/demo_applications.json`.

| Role | Email | Password |
| --- | --- | --- |
| Client A | `alex@northstar.example.test` | `DemoPass!2026` |
| Client B | `morgan@brightline.example.test` | `DemoPass!2026` |
| Reviewer | `reviewer@intake.example.test` | `DemoPass!2026` |

These accounts exist only after explicit local seeding. Do not use them in a deployment.

The database port is bound to localhost. The web and API ports are also bound to localhost in Compose.

## Local development without Compose builds

Compose remains the easiest way to run PostgreSQL. With the database running, use Python 3.10+ and Node 22+:

```sh
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/alembic upgrade head
DEMO_MODE=1 DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/python -m app.seed
COOKIE_SECURE=false DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/uvicorn app.main:app --reload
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

| Variable | Purpose | Local default |
| --- | --- | --- |
| `POSTGRES_DB` | Database name | `intake` |
| `POSTGRES_USER` | Database role | `intake` |
| `POSTGRES_PASSWORD` | Local database password | `local_demo_only` |
| `DATABASE_URL` | API/Alembic SQLAlchemy URL from inside Compose | `postgresql+psycopg://intake:local_demo_only@db:5432/intake` |
| `VITE_API_URL` | Browser API origin | `http://localhost:8000` |
| `COOKIE_SECURE` | Require HTTPS for the session cookie | `false` for localhost HTTP; set `true` with HTTPS |
| `DEMO_MODE` | Explicit gate for the seed command | Unset; pass `1` only when seeding |

Only `localhost:5173` and `127.0.0.1:5173` are allowed browser origins in this local build. Session tokens stay in HttpOnly cookies; the browser keeps the CSRF token in memory and reloads it from `/auth/me`.

## Architecture

Solid arrows and nodes are implemented. Dashed arrows and parenthesized nodes are planned for later phases.

```mermaid
flowchart LR
  B[Browser] -->|HTTP| W[React web]
  W -->|REST with session cookie| A[FastAPI API]
  A -->|auth and workflow rules| S[Domain services]
  S -->|SQLAlchemy| D[(PostgreSQL + pgvector)]
  S -.->|tools| M([MCP server, planned])
  S -.->|jobs| R([Redis, planned])
  R -.->|queue| Q([RQ worker, planned])
  Q -.->|files| F([Private storage, planned])
  A -.->|optional generation/embeddings| O([Model provider, planned])
```

FastAPI owns authentication and REST APIs now. `backend/app/workflow.py` owns transition and blocker rules. The API also records decisions and audit events. Assistant orchestration, MCP client access, worker processing and private file storage are planned. See [the domain contract](docs/domain.md) for the state diagram and current approval gate.

## Structure

- `frontend/`: Vite client and reviewer screens, shared Button and npm lockfile.
- `backend/app/`: FastAPI app, auth, models, workflow rules and seed command.
- `backend/data/`: preserved source for synthetic initial records.
- `backend/alembic/`: pgvector and core workflow migrations.
- `backend/requirements.lock`: pinned Python environment.
- `DESIGN.md`: UI direction and current design decisions.
- `UX-CONTRACT.md`: canonical controls and screen behaviors.
- `docs/domain.md`: role, state and document gate rules.
- `PHASES.md`: approval status, criteria, checks and limitations.

## Current limitations

No upload, document verification, correction replacement or final approval is available yet. The two submitted seed records bypass the document gate only as clearly labelled synthetic setup records; API clients cannot submit new records without required documents. Login throttling and account management are not implemented, so demo credentials must remain local. The health endpoint is an operational check. Docker, browser and database verification results are recorded in `PHASES.md` after each phase.

## Dependency references

The setup follows the current [shadcn/ui Vite guide](https://ui.shadcn.com/docs/installation/vite), [Tailwind Vite guide](https://tailwindcss.com/docs/installation/using-vite), and [pgvector Docker instructions](https://github.com/pgvector/pgvector#docker).
