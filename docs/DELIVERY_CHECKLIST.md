# CareFlow AI — Dated Development Checklist (Dec 7–22, 2026)

Target Demo-Ready MVP Date: **December 22, 2026**

---

## Phase 1: Foundation & Architecture (Dec 7–8, 2026)
- [x] **Dec 7:** Inspect repository and review CareFlow AI HLD v0.1 PDF
- [x] **Dec 7:** Confirm HealthFlow MVP scope & exclusions (`docs/MVP_SCOPE.md`)
- [x] **Dec 7:** Create `AGENTS.md`, `.gitignore`, `.env.example` templates, and `README.md`
- [x] **Dec 7:** Author architecture, database schema, API contract, agent/safety spec, project structure, checklist, and risk register in `docs/`
- [x] **Dec 8:** Create `docker-compose.yml` (PostgreSQL 16), scaffold `backend/` and `frontend/` project skeletons (`pyproject.toml`, `package.json`, health check endpoint, base Vite app)
- [ ] **Dec 8 (Next):** Initialize Git repository (`git init`) and confirm initial commit

## Phase 2: Frontend Shell & Overview Dashboard (Dec 9–10, 2026)
- [x] **Dec 9:** Configure Tailwind CSS, shadcn/ui primitives, React Router, TanStack Query, Axios client, and Demo Role Switcher context
- [x] **Dec 9:** Build Enterprise Hospital SaaS shell (deep navy sidebar, light neutral canvas, teal primary accent, persistent `DEMONSTRATION DATA — SYNTHETIC ONLY` banner)
- [x] **Dec 10:** Implement Overview Dashboard (8 KPI cards, Recharts operational charts, recent activity feed, backend `/api/v1/health` live badge) + baseline Vitest tests

## Phase 3: Bed Management UI & Contracts (Dec 11–12, 2026)
- [ ] **Dec 11:** Implement Bed Management page (Bed ID, Ward, Occupancy, Vacancy Confirmation, Restriction Status, Cleaning Status, Inspection Status, Readiness Status)
- [ ] **Dec 12:** Add search, multi-facet filters, and detailed bed drawer/modal showing authoritative facts vs. AI recommendations

## Phase 4: Backend Core & Database (Dec 13–14, 2026)
- [ ] **Dec 13:** Implement SQLAlchemy 2.x models for all 11 tables, Alembic initial migration, and deterministic synthetic seed script (`app/db/seed.py`)
- [ ] **Dec 14:** Implement shared event envelope ingestion (`POST /api/v1/events`), schema/version validation, `event_id` deduplication, out-of-order check, Bed/Dashboard/Audit read endpoints, and Pytest ingestion tests

## Phase 5: Housekeeping Workflows & Mock Connectors (Dec 15–16, 2026)
- [ ] **Dec 15:** Implement typed allowlisted mock connectors (`mock_ehr`, `mock_bed_mgmt`, `mock_housekeeping`, `mock_inspection`) with idempotency keys, bounded retries, and fault simulation
- [ ] **Dec 16:** Implement Housekeeping Work Orders backend API + Frontend Housekeeping Work Orders page (create, assign, progress update, SLA tracking) + Connector Health page

## Phase 6: LangGraph Agents & Deterministic Policy Gateway (Dec 17–18, 2026)
- [ ] **Dec 17:** Implement Workflow State Machine, Deterministic Policy Gateway (`RULE-001`..`RULE-006`), kill switch & queue pause, and `LLMProvider` adapter (`mock` + `azure_openai`)
- [ ] **Dec 18:** Implement 4-node LangGraph workflow (`Intake & Validation`, `Bed & Resource`, `Housekeeping`, `Safety & Verification`) + Frontend AI Agent Control Center with React Flow (`@xyflow/react`) visualization

## Phase 7: Inspection, Approvals & Read-Back Verification (Dec 19, 2026)
- [ ] **Dec 19:** Implement Inspection evidence service, role-enforced Approve/Reject endpoints (`403` for unauthorized roles), policy-gated bed readiness write, and authoritative read-back verification + Frontend Inspection & Approvals page

## Phase 8: Exception Management & Audit Integration (Dec 20, 2026)
- [ ] **Dec 20:** Connect Frontend Exception Management page (all 8 exception types + staff escalation actions) and Audit & Activity Logs page (correlation ID, policy version, approval evidence, receipts, verification results) to live backend APIs

## Phase 9: Comprehensive Testing & Bug Fixing (Dec 21, 2026)
- [ ] **Dec 21:** Run full automated acceptance suite covering all 14 required test scenarios (Pytest + HTTPX) and frontend component/flow tests (Vitest + RTL)
- [ ] **Dec 21:** Verify release gates: 0 false-ready beds, 0 unauthorized clinical actions, 0 duplicate work orders, 100% read-back verification; fix any defects

## Phase 10: Final Demonstration & Documentation Polish (Dec 22, 2026)
- [ ] **Dec 22:** End-to-end live demo dry run (happy path + failure/exception scenarios + kill switch + connector fault simulation)
- [ ] **Dec 22:** Finalize `README.md`, verify `API_CONTRACT.md` & `DATABASE_SCHEMA.md` parity, clean up repo, and tag MVP demo release
