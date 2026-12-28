# CareFlow AI — HealthFlow MVP

> **DEMONSTRATION NOTICE:** CareFlow AI (HealthFlow MVP) operates strictly on **synthetic data** and **local mock hospital connectors**. It must never be connected to live patient records or production clinical systems.

**CareFlow AI** is a local, synthetic-data implementation of non-clinical post-discharge bed turnover. It includes configurable wards and ward types, persistent bed administration, application-layer hospital scoping, deterministic workflow services, role checks, mock connectors, authorized human approvals, read-back verification, and database-backed audit history. It is not yet a production hospital platform.

**Core principle:** *AI models propose actions; deterministic policy controls authorize permitted actions.*

---

## Primary HealthFlow Workflow

1. **Confirmed patient discharge & physical bed vacancy** (synthetic EHR / Bed Management event)
2. **Event validation** (schema, identity, version, deduplication, authoritative status)
3. **Bed & resource checks** (physical vacancy confirmation, occupancy, isolation/maintenance restrictions, resource availability)
4. **Housekeeping work-order creation** (typed connector with idempotency key)
5. **Cleaning progress tracking** (SLA monitoring & staff updates)
6. **Authorized inspection & staff sign-off** (evidence capture & role-checked approval)
7. **Bed-readiness update** (gated on valid inspection approval & policy check)
8. **Authoritative read-back verification** (reconcile external write against source state)
9. **Audit logging** (immutable audit trail with correlation ID, policy version, receipts, and verification results)

---

## Documentation Index

Before modifying code, review [AGENTS.md](AGENTS.md) and the specifications in `docs/`:

- [MVP Scope & Acceptance Criteria](docs/MVP_SCOPE.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Contract](docs/API_CONTRACT.md)
- [Agent Workflow & Safety Controls](docs/AGENT_WORKFLOW_AND_SAFETY.md)
- [Planned Project Structure](docs/PROJECT_STRUCTURE.md)
- [Dated Delivery Checklist (Dec 7–22, 2026)](docs/DELIVERY_CHECKLIST.md)
- [Technical Risks & Mitigations](docs/RISKS_AND_MITIGATIONS.md)

---

## Planned Repository Structure

```text
careflow-ai/
├── AGENTS.md
├── README.md
├── .gitignore
├── docker-compose.yml          # Local PostgreSQL 16 service (added in Foundation phase)
├── docs/                       # Architecture, contracts, checklist, risk register
├── backend/                    # FastAPI + SQLAlchemy + Alembic + LangGraph + Pytest
│   ├── .env.example
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   ├── app/
│   └── tests/
└── frontend/                   # React + TypeScript + Vite + Tailwind + shadcn/ui + Vitest
    ├── .env.example
    ├── package.json
    └── src/
```

---

## Setup Instructions (Independent Backend & Frontend)

> **Current Phase Status:** The frontend modules and local demo login are connected to the PostgreSQL-backed synthetic workflow. The Agent Control Center now displays actual four-node LangGraph executions and checkpointed run history. The deterministic graph is not production authentication, an LLM service, or a connection to real hospital systems.

### Prerequisites
- **Python**: 3.12+ (verified local: 3.13.5)
- **Node.js**: 20+ / npm 10+ (verified local: Node v22.17.1, npm 11.6.1)
- **PostgreSQL**: 16+ (local installation or Docker Desktop)
- **Azure OpenAI**: **Not required** — `LLM_PROVIDER=mock` runs deterministically offline.

### 1. Database Setup (PostgreSQL)
Start PostgreSQL 16 with Docker Compose:
```powershell
docker compose up -d postgres
```
Or point `DATABASE_URL` in `backend/.env` to any running local PostgreSQL 16 instance.

### 2. Backend Setup (`backend/`)
```powershell
cd backend
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"

# Apply schema migrations
python -m alembic upgrade head

# Local development/testing only: add synthetic seed records. Never run this in production.
python -m app.db.seed

# Start FastAPI server (http://localhost:8000)
python -m uvicorn app.main:app --reload --port 8000

# Run backend test suite
python -m pytest
```

### 3. Frontend Setup (`frontend/`)
```powershell
cd frontend
Copy-Item .env.example .env
npm install

# Start Vite dev server (http://localhost:5173)
npm run dev

# Run frontend unit/component tests
npm test
```

---

## Target Delivery Window
- **Kickoff:** December 7, 2026
- **Demo-Ready MVP Target:** December 22, 2026

## Live Demo

The login screen provides local-only demo personas (password: `demo123`):

| Username | Role |
|---|---|
| `admin` | Operations Admin |
| `coordinator` | Bed Coordinator |
| `housekeeping` | Housekeeping Supervisor |
| `inspector` | Inspector |
| `auditor` | Auditor (read-only) |

1. Sign in as `admin`; review **Overview Dashboard** and **Ward Management**. Ward types are configurable, ward summaries show live counts, and new bed identifiers are generated by the selected ward.
2. Sign in as `coordinator`; in **Bed Management**, find an occupied unrestricted bed such as `BED-MED-201` and confirm physical vacancy only after the synthetic patient has left.
3. Sign in as `housekeeping`; create a work order for that confirmed bed, enter the assigned staff ID and name, then update it to **In Progress** and **Completed**. No staff directory is connected.
4. Sign in as `inspector`; record checklist evidence, pass the inspection, and approve readiness. The mock bed connector must read back `READY` before the bed changes to ready.
5. To demonstrate failure/rework, use the seeded `BED-SEMI-212` failed-inspection scenario in **Inspection & Bed Approval** and **Housekeeping Work Orders**; complete corrective cleaning and inspect again.
6. Review alerts, exceptions, agent activity, and audit entries. Sign in as `auditor` to confirm records are visible but actions are disabled.
7. Refresh the browser and confirm the PostgreSQL-backed state remains.
8. Automated scenarios remain available to development/test environments through the backend APIs; they are not exposed in normal application navigation.

Synthetic seed and scenario reset APIs are available only when `DEBUG=true`. They are disabled when `DEBUG=false` and must never be enabled in a production deployment.

On **Alerts & Notifications**, staff with permission can acknowledge a new alert. Inspectors and Operations Admins can resolve an acknowledged alert after entering a short note. Both actions are recorded in the audit log. The seeded demo alerts show an active restriction and an unconfirmed vacancy; neither should be bypassed to start cleaning.

The Operations Admin can simulate a bed-connector failure or verification mismatch through `POST /api/v1/connectors/bed-management/simulate` only in development (`DEBUG=true`). The integrations remain simulated; do not enter real patient information. PostgreSQL must be running before applying migrations or starting the backend.

## Final MVP Status

Verified for demonstration:

- All five demo roles can view operational modules.
- Operations Admin can manage configurable ward types, wards, bed numbering, bed transfers, and deactivation; transfers are audited and historical records are retained.
- Existing records are migrated to a default hospital and ORM operations are scoped to that hospital.
- Backend role headers enforce unauthorized actions with HTTP 403/401.
- Physical vacancy, cleaning, inspection, and final read-back are separate stages.
- Failed inspection requires corrective cleaning and a reinspection.
- Duplicate, stale, invalid, and ready-bed out-of-order event attempts are rejected and recorded.
- Scenario persistence is verified by reading committed records from a fresh database session. Restart survival should be confirmed in the target local environment by restarting FastAPI and refreshing the app.
- Alerts, exceptions, audit history, dashboard metrics, and reset are database-backed.
- Connector Health separately shows API, PostgreSQL, and four labeled mock integrations.
- Bed restriction and occupancy corrections are available to authorized staff.
- Development scenario APIs provide 24 database-backed success and exception cases across 12 modules, with role-specific execution, persisted results, audit history, and a reset guard. They are not in normal application navigation.

## Known limitations

- Authentication is a local demo header/persona mechanism; it is not production identity or authorization.
- Hospital ownership is present in the schema and the current application is scoped to `hospital-default`, but no persistent user/hospital membership model, per-user tenant context, or PostgreSQL row-level security exists. Multi-hospital deployment is not yet safe.
- Ward codes are unique within a hospital; bed codes remain globally unique. Staff assignments accept manually entered IDs/names and are not validated against a hospital directory.
- Hospital connectors are deterministic mocks. No real EHR, housekeeping, bed-management, or inspection system is connected.
- The AI Control Center runs a deterministic four-node LangGraph StateGraph and displays persisted node decisions and execution history. It does not call an LLM; all policy and safety gates remain in backend services.
- LangGraph checkpoints use PostgreSQL when configured. The checkpoint tables are initialized by the LangGraph PostgreSQL checkpointer on the first graph execution; Alembic adds the application-facing `agent_executions` history table.
- The health endpoint verifies PostgreSQL but is not a production monitoring or secret-safe observability implementation.
- The bundle is a monolithic frontend build and will show a large-chunk warning.
- The project dependency set is validated inside `backend/.venv`. `langchain-anthropic` is not used or declared by this project; a conflicting copy in a shared global Python environment should not be installed into the project environment.

## Deployment requirements

This MVP is not production-ready as-is. A production deployment requires:

- Set `DEBUG=false` and `DEMO_AUTH_ENABLED=false`; replace demo headers with an identity provider and server-managed sessions or tokens.
- Add persistent user and hospital-membership records, bind the authenticated hospital to each request, and enforce tenant isolation at the database layer before enabling multiple hospitals.
- Replace mock connectors with authenticated hospital interfaces, network controls, and verified provider contracts.
- Store secrets in a secret manager and restrict CORS.
- Configure PostgreSQL backups, migrations, TLS, monitoring, and alerting.
- Add an Azure OpenAI provider only after clinical/safety review and secure credential management; no model integration is active.
- Run HTTPS frontends behind a reverse proxy and use a production ASGI server.
