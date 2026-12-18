# CareFlow AI — System Architecture

**Version:** 1.0 (HealthFlow MVP)  
**Aligned with:** CareFlow AI HLD v0.1 (`02 / Azure architecture`, `03 / Agent design & data`, `05 / Governance`)

---

## 1. Architectural Philosophy

CareFlow AI implements an **event-driven, closed-loop automation pipeline** built around four strict boundaries:

1. **Proposal vs. Authorization Separation:** LangGraph agents and optional LLM reasoning generate structured proposals/plans; a **deterministic Python Policy Gateway** authorizes or blocks every state transition and external action.
2. **Fact vs. Hypothesis Separation:** Authoritative facts from source connectors (EHR, Bed Management, Housekeeping, Inspection) are stored and displayed separately from AI agent recommendations.
3. **Idempotent Execution + Read-Back Verification:** Every external write uses a deterministic idempotency key and is followed by an authoritative read-back check before marking a case `VERIFIED`.
4. **Local MVP Fidelity to Azure Target HLD:** Every local MVP module maps cleanly to an Azure HLD component without requiring Azure credentials to run locally.

---

## 2. HLD-to-Local MVP Component Mapping

| HLD Layer | Azure Production Target (HLD v0.1) | HealthFlow Local MVP Implementation |
|---|---|---|
| **Event Intake** | Azure Functions + Service Bus | FastAPI ingestion service (`app/ingestion/`) + PostgreSQL event ledger & dead-letter tracking |
| **Agent Runtime** | FastAPI + LangGraph on Azure Container Apps + Azure OpenAI | FastAPI + LangGraph workflow (`app/orchestration/`, `app/agents/`) + configurable `LLMProvider` (`mock` deterministic default or `azure_openai`) |
| **Control Plane** | Deterministic Policy Gateway, Entra ID, Key Vault | Python Deterministic Policy Gateway (`app/policy/`) + local demo RBAC (`app/core/auth.py`) + `.env` config |
| **Execution** | Typed, allowlisted connectors with APIM / FHIR / HL7 | Typed Python connector interfaces (`app/connectors/`) with local stateful mock services + fault simulation |
| **State & Evidence** | Azure Database for PostgreSQL + encrypted Blob Storage | PostgreSQL 16 (SQLAlchemy 2.x + Alembic) storing normalized state, evidence refs, receipts, and immutable audit logs |
| **Experience & Operations** | React / TypeScript Console + Azure Monitor / Log Analytics | React + Vite + TypeScript 8-page operational console + structured JSON logging with `correlation_id` + Connector Health view |

---

## 3. Backend 9-Layer Responsibility Separation

No business logic may live in `app/main.py` or FastAPI route handlers.

```text
HTTP / Event Input
       │
       ▼
1. API Layer (app/api/v1/)            — FastAPI routers, Pydantic DTOs, demo RBAC dependencies
       │
       ▼
2. Event Ingestion (app/ingestion/)   — Envelope validation, schema version check, event_id deduplication, out-of-order check
       │
       ▼
3. Workflow Orchestration (app/orchestration/) — Case lifecycle, LangGraph runner, valid state machine transitions, kill switch check
       │
       ├──► 4. Agent Logic (app/agents/)       — 4 logical LangGraph nodes + LLMProvider adapter (structured outputs only)
       │
       ├──► 5. Policy Gateway (app/policy/)    — Deterministic rules (vacancy, restrictions, clinical block, RBAC/approval gates)
       │
       ├──► 6. Connector Execution (app/connectors/) — Typed allowlisted adapters (Mock EHR, Bed Mgmt, Housekeeping, Inspection) + idempotency + retries
       │
       ├──► 7. Approval Management (app/approvals/) — Inspection evidence validation, authorized sign-off, rejection & expiry
       │
       ├──► 8. Verification (app/verification/) — Authoritative read-back comparison, mismatch exception raising
       │
       └──► 9. Audit Logging (app/audit/)      — Append-only audit events, policy version, receipts, redacted payloads
```

---

## 4. End-to-End Data & Control Flow

```text
[1] POST /api/v1/events (Shared Event Envelope)
        │
        ▼
[2] Ingestion: Validate schema & version, check unique event_id
        │  ├── Invalid schema ──► Reject (422) + record validation audit/dead-letter
        │  └── Duplicate event_id ──► Return idempotent replay result (no duplicate case/WO)
        ▼
[3] Create/Load WorkflowCase (RECEIVED) ──► Audit Log
        │
        ▼
[4] LangGraph Orchestrator (checks Kill Switch & Queue Pause first)
        ├── Node 1: Intake & Validation ──► VALIDATED (or ESCALATED/FAILED)
        ├── Node 2: Bed & Resource Check ──► Verify physical vacancy, occupancy, restrictions, staff/equipment
        │       └── Missing vacancy / restriction / clinical flag ──► ESCALATED
        ├── Node 3: Housekeeping ──► Policy Gate ──► Create Work Order (idempotency key) ──► PLANNED / AWAITING_APPROVAL
        │
        [Human / Demo Staff Actions]
        ├── Housekeeping Supervisor updates cleaning progress (PENDING → IN_PROGRESS → COMPLETED)
        ├── Authorized Inspector submits inspection evidence + approves/rejects
        │
        └── Node 4: Safety & Verification ──► Policy Gate checks sign-off & evidence
                ├── Missing/Rejected sign-off ──► ESCALATED
                └── Approved ──► EXECUTING: Update Bed Readiness (idempotent write)
                                        │
                                        ▼
                                 Read-Back Verification
                                   ├── Match ──► VERIFIED + Audit Receipt
                                   └── Mismatch ──► ESCALATED + Verification Exception
```

---

## 5. Frontend Architecture & Design Direction

### Visual System
- **Sidebar:** Deep navy (`#0F172A` / `slate-900`) fixed navigation rail with clear synthetic/demo mode banner.
- **Page Canvas:** Light neutral (`#F8FAFC` / `slate-50`) background with crisp white (`#FFFFFF`) cards, `1px` subtle borders, and restrained elevation.
- **Primary Accent:** Healthcare teal (`#0D9488` / `teal-600`) for primary actions and active indicators; semantic status badges (emerald verified, amber awaiting approval/warning, rose escalated/failed, slate neutral).
- **Explicit Labeling:** Persistent header/banner displaying `DEMONSTRATION DATA — SYNTHETIC ONLY` plus clear badges separating `Authoritative Source Fact` from `AI Agent Recommendation`.

### 8 Required Console Pages
1. **Overview Dashboard** (`/`) — KPI summary cards (total, occupied, confirmed vacant, cleaning pending, cleaning in progress, awaiting inspection, verified ready, open exceptions), operational KPI charts (Recharts), recent workflow activity, synthetic data banner, and quick scenario simulator trigger.
2. **Bed Management** (`/beds`) — Searchable, filterable bed registry with Bed ID, Ward, Occupancy, Vacancy Confirmation, Restrictions, Cleaning Status, Inspection Status, Readiness Status, and slide-over/detail view.
3. **AI Agent Control Center** (`/agents`) — Interactive React Flow (`@xyflow/react`) workflow graph visualizing the 4 agents (`Intake & Validation`, `Bed & Resource`, `Housekeeping`, `Safety & Verification`), current stage, execution status, agent activity, evidence references, errors, escalations, human approval gates, and kill switch / queue pause controls.
4. **Housekeeping Work Orders** (`/work-orders`) — Work-order ID, Bed ID, cleaning category, assigned staff, created timestamp, progress, SLA status, and progress update controls for authorized demo roles.
5. **Inspection & Approvals** (`/inspections`) — Pending inspections, evidence viewer/entry, authorized inspector identity, approval/rejection actions with mandatory rejection reason and timestamp.
6. **Exception Management** (`/exceptions`) — Staff escalation inbox covering all 8 exception categories with root cause, authoritative state vs. agent findings, and resolution/retry actions.
7. **Audit & Activity Logs** (`/audit-logs`) — Searchable immutable log showing Event ID, Correlation ID, Case ID, Actor, Action, Timestamp, Policy Version, Approval Evidence, Action Receipt, and Verification Result.
8. **Connector Health** (`/connectors`) — Live health status, latency, last check, and fault-simulation controls for Mock EHR, Mock Bed Management, Mock Housekeeping, and Mock Inspection systems.
