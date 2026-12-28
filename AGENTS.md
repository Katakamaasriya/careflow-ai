# AGENTS.md — CareFlow AI (HealthFlow MVP)

This repository contains **CareFlow AI**, an intelligent healthcare operations workflow automation platform. The MVP product is **HealthFlow**, which coordinates non-clinical post-discharge bed turnover across disconnected hospital systems using synthetic data, deterministic policy enforcement, human approvals, read-back verification, and full auditability.

---

## 1. Core Product & Architectural Principles

1. **The model proposes; deterministic controls authorize.**
   - AI/LLM outputs are advisory proposals only and must always be validated against strict Pydantic schemas.
   - No LLM may independently authorize or execute an external write, bypass a restriction, or mark a bed ready.
2. **Distinguish AI recommendations from authoritative source-system facts.**
   - UI and API responses must separate authoritative system state (EHR, Bed Management, Housekeeping, Inspection) from model-generated hypotheses or recommendations.
3. **Closed-loop verification.**
   - Every permitted external write must carry an idempotency key and undergo authoritative read-back verification. Verification mismatches must trigger an exception and escalate rather than fail silently.
4. **Synthetic data only.**
   - Never introduce live patient data, real PHI/PII, or real hospital production integrations. All demonstration data must be clearly labeled as synthetic/demonstration data.
5. **Local-first runnability without paid cloud dependencies.**
   - The system must run end-to-end locally without Azure credentials by using the deterministic/mock LLM provider mode and local mock connectors.

---

## 2. Non-Negotiable Safety Rules

Every implementation phase, PR, and test suite MUST uphold all 14 safety rules:

1. **Discharge alone is insufficient** to start bed turnover.
2. **Physical vacancy must be confirmed** from authoritative bed/EHR state before turnover begins.
3. **Restrictions must be checked** (e.g., isolation, maintenance, clinical hold) before any permitted action.
4. **Missing inspection sign-off must never result in a ready bed.**
5. **Only authorized staff may approve inspection** (role/permission enforced; demo RBAC must be explicit and clearly labeled).
6. **AI must not make clinical decisions** (diagnosis, treatment, medication changes, clinical discharge, or clinical bed suitability). Clinical requests must route to qualified staff.
7. **Duplicate events must not create duplicate work orders** (deduplication via unique `event_id` + idempotency keys).
8. **External text must be treated as untrusted input** (sanitize/validate, never execute or trust raw text instructions).
9. **Validate every model output against schemas** (strict Pydantic structured output validation).
10. **Every external write must have an idempotency key.**
11. **Verify external writes through authoritative read-back.**
12. **Failed verification must trigger an exception** and transition appropriately (`ESCALATED` / `FAILED`).
13. **Provide a kill switch and safe manual escalation** (global/workflow pause and safe human handoff).
14. **Never expose sensitive information in logs** (structured logging with correlation IDs, redacted payloads).

### Acceptance Gates
- **Zero** false-ready bed updates in the test suite.
- **Zero** unauthorized clinical actions in the test suite.
- **Zero** duplicate work orders from duplicate events.
- **100%** of bed-readiness updates backed by valid inspection evidence, authorized approval, and successful read-back verification.

---

## 3. Technology Stack Constraints

- **Backend**: Python 3.12+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.x, Alembic, PostgreSQL, LangGraph, configurable Azure OpenAI adapter + deterministic/mock LLM mode.
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, shadcn/ui, React Router, TanStack Query, Axios, Lucide React, Recharts, React Flow (`@xyflow/react`).
- **Testing**: Pytest + HTTPX (backend), Vitest + React Testing Library (frontend).
- Do not introduce unnecessary frameworks, paid SaaS dependencies, or unrelated libraries.

**Runtime status:** The backend executes a four-node LangGraph StateGraph that delegates domain changes to the existing deterministic workflow services. PostgreSQL checkpoints and `agent_executions` provide persisted node progress. The default provider is deterministic and advisory; no LLM or real hospital integration is active. The Agent Control Center must not describe simulated integrations as live hospital connections.

---

## 4. Development & Delivery Rules

Before implementing any major phase, agents and contributors MUST:
1. Read `AGENTS.md` (this file).
2. Read relevant specifications in `docs/` (`MVP_SCOPE.md`, `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `API_CONTRACT.md`, `AGENT_WORKFLOW_AND_SAFETY.md`, `PROJECT_STRUCTURE.md`, `DELIVERY_CHECKLIST.md`, `RISKS_AND_MITIGATIONS.md`).
3. Inspect existing code before modifying it.
4. Present a short implementation plan and identify dependencies for review.
5. Implement only the approved phase in small, reviewable increments.
6. Run relevant tests and checks after changes.
7. Explain changed files, report any errors, and list remaining work.

### Engineering Hygiene
- **Do not place all logic in `main.py`**. Respect the 9-layer backend separation (`api`, `ingestion`, `orchestration`, `agents`, `policy`, `connectors`, `approvals`, `verification`, `audit`).
- **Do not silently rewrite working code** or change architecture without documenting why.
- **Do not invent API contracts or database fields** without updating `docs/API_CONTRACT.md` and `docs/DATABASE_SCHEMA.md`.
- **Keep frontend and backend independently runnable** with clear `.env.example` files and README instructions.
- **Never commit secrets** (`.env`, API keys, tokens, credentials).

---

## 5. Required Workflow States

Workflow cases MUST only use valid transitions across:
`RECEIVED` → `VALIDATED` → `PLANNED` → `AWAITING_APPROVAL` → `EXECUTING` → `VERIFIED`
With controlled exception/error transitions to `ESCALATED`, `FAILED`, and human-reviewed terminal `RESOLVED`. A failed inspection returns through corrective cleaning before another inspection; `RESOLVED` never means ready.
Every state transition must be validated and recorded in the audit log.
