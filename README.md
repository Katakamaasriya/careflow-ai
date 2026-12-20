# CareFlow AI — HealthFlow MVP

> **DEMONSTRATION NOTICE:** CareFlow AI (HealthFlow MVP) operates strictly on **synthetic data** and **local mock hospital connectors**. It must never be connected to live patient records or production clinical systems.

**CareFlow AI** is an intelligent hospital operations workflow automation platform that coordinates non-clinical post-discharge bed turnover across disconnected hospital systems—combining LangGraph workflow orchestration with deterministic policy enforcement, authorized human approvals, read-back verification, and full auditability.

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

> **Current Phase Status:** The frontend demo pages and local demo login are in place. The backend now has a first persistent workflow slice for synthetic vacancy events, cleaning work orders, inspection evidence, readiness approval, read-back verification, and audit history. This is not a production authentication system or a complete clinical operations platform.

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

# Create the workflow tables and add synthetic demo beds
python -m alembic upgrade head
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

## Current Demo Workflow
1. Sign in as Bed Coordinator and open **Bed Management**.
2. Choose a vacant bed with confirmed vacancy and no restriction, then select **Start cleaning**.
3. Sign in as Housekeeping Supervisor and move its work order to **In Progress**, then **Completed**.
4. Sign in as Inspector, open **Inspection & Bed Approval**, record checklist notes, and save the inspection.
5. Approve the readiness update. The mock bed connector is read back before the case is marked verified.

The live demo reset is available in **AI Agent Control Center → Repeatable demo data** for Operations Admin. The reset restores 16 synthetic beds across 4 wards and clears workflow/alert history without changing project configuration.

On **Alerts & Notifications**, staff with permission can acknowledge a new alert. Inspectors and Operations Admins can resolve an acknowledged alert after entering a short note. Both actions are recorded in the audit log. The seeded demo alerts show an active restriction and an unconfirmed vacancy; neither should be bypassed to start cleaning.

The Operations Admin can simulate a bed-connector failure or verification mismatch through `POST /api/v1/connectors/bed-management/simulate` in the local API docs at `http://localhost:8000/docs`. All records and sample beds are synthetic; use demonstration-only inspection notes and never enter patient details. PostgreSQL must be running before applying migrations or starting the backend.
