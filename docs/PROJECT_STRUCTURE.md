# CareFlow AI — Planned Project Structure

This document defines the target repository layout so frontend and backend remain cleanly modularized and independently runnable.

```text
careflow-ai/
├── AGENTS.md
├── README.md
├── .gitignore
├── docker-compose.yml                      # Local PostgreSQL 16 service
├── docs/
│   ├── MVP_SCOPE.md
│   ├── ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── API_CONTRACT.md
│   ├── AGENT_WORKFLOW_AND_SAFETY.md
│   ├── PROJECT_STRUCTURE.md
│   ├── DELIVERY_CHECKLIST.md
│   └── RISKS_AND_MITIGATIONS.md
│
├── backend/
│   ├── .env.example
│   ├── pyproject.toml                      # Dependencies, pytest, ruff config
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                         # FastAPI app factory, CORS, router registration ONLY
│   │   ├── core/
│   │   │   ├── config.py                   # Pydantic Settings (.env)
│   │   │   ├── auth.py                     # Demo RBAC dependencies (X-Demo-Actor, X-Demo-Role)
│   │   │   ├── logging.py                  # Structured logging with correlation_id & PII redaction
│   │   │   └── exceptions.py               # Domain exceptions & standard error handlers
│   │   ├── db/
│   │   │   ├── base.py                     # SQLAlchemy DeclarativeBase & engine/session
│   │   │   ├── models.py                   # All 11 normalized ORM tables
│   │   │   └── seed.py                     # Synthetic hospital seed script
│   │   ├── schemas/                        # Pydantic request/response & event envelope DTOs
│   │   │   ├── common.py
│   │   │   ├── events.py
│   │   │   ├── beds.py
│   │   │   ├── cases.py
│   │   │   ├── work_orders.py
│   │   │   ├── inspections.py
│   │   │   ├── audit.py
│   │   │   └── connectors.py
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── router.py
│   │   │       ├── health.py
│   │   │       ├── events.py
│   │   │       ├── cases.py
│   │   │       ├── beds.py
│   │   │       ├── work_orders.py
│   │   │       ├── inspections.py
│   │   │       ├── audit.py
│   │   │       └── connectors.py
│   │   ├── ingestion/                      # Layer 2: Event validation, deduplication, out-of-order check
│   │   │   └── service.py
│   │   ├── orchestration/                  # Layer 3: State machine & LangGraph workflow runner
│   │   │   ├── state_machine.py
│   │   │   └── workflow.py
│   │   ├── agents/                         # Layer 4: 4 logical agents + LLMProvider (mock/azure_openai)
│   │   │   ├── llm_provider.py
│   │   │   ├── schemas.py
│   │   │   ├── intake_agent.py
│   │   │   ├── bed_resource_agent.py
│   │   │   ├── housekeeping_agent.py
│   │   │   └── safety_verification_agent.py
│   │   ├── policy/                         # Layer 5: Deterministic Policy Gateway
│   │   │   └── gateway.py
│   │   ├── connectors/                     # Layer 6: Typed allowlisted mock connectors + fault injection
│   │   │   ├── base.py
│   │   │   ├── mock_ehr.py
│   │   │   ├── mock_bed_mgmt.py
│   │   │   ├── mock_housekeeping.py
│   │   │   ├── mock_inspection.py
│   │   │   └── registry.py
│   │   ├── approvals/                      # Layer 7: Inspection evidence & authorized sign-off service
│   │   │   └── service.py
│   │   ├── verification/                   # Layer 8: Authoritative read-back verification service
│   │   │   └── service.py
│   │   └── audit/                          # Layer 9: Immutable audit logging service
│   │       └── service.py
│   └── tests/
│       ├── conftest.py
│       ├── test_events_ingestion.py
│       ├── test_policy_and_restrictions.py
│       ├── test_housekeeping_workflow.py
│       ├── test_inspections_and_approvals.py
│       ├── test_verification_and_audit.py
│       └── test_end_to_end_healthflow.py
│
└── frontend/
    ├── .env.example
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── index.css
        ├── api/                            # Axios client & typed API hooks (TanStack Query)
        │   ├── client.ts
        │   └── queries.ts
        ├── context/
        │   └── DemoAuthContext.tsx         # Demo persona/role switcher state
        ├── types/                          # TypeScript interfaces matching API_CONTRACT.md
        │   └── careflow.ts
        ├── components/
        │   ├── layout/
        │   │   ├── AppShell.tsx            # Deep navy sidebar + demo banner + top bar
        │   │   └── StatusBadge.tsx
        │   ├── agents/
        │   │   └── WorkflowFlowGraph.tsx   # React Flow (@xyflow/react) 4-agent diagram
        │   └── ui/                         # shadcn/ui components
        ├── pages/
        │   ├── OverviewDashboard.tsx
        │   ├── BedManagement.tsx
        │   ├── AgentControlCenter.tsx
        │   ├── HousekeepingWorkOrders.tsx
        │   ├── InspectionApprovals.tsx
        │   ├── ExceptionManagement.tsx
        │   ├── AuditLogs.tsx
        │   └── ConnectorHealth.tsx
        └── test/
            ├── setup.ts
            └── App.test.tsx
```
