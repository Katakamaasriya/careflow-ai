# CareFlow AI — API Contract (v1)

**Base URL:** `/api/v1`  
**Content-Type:** `application/json`  
**Demo Auth Header:** `X-Demo-Actor` + `X-Demo-Role` (explicitly labeled local demo RBAC — non-production)

---

## 1. Local Demo Authentication & RBAC

For the MVP, CareFlow AI uses a **clearly labeled local demo authentication mechanism** (`DEMO_AUTH_ENABLED=true`) rather than production Entra ID/OIDC:

- Clients pass demo role headers (or select active demo persona in the frontend switcher):
  - `X-Demo-Actor`: e.g. `demo.inspector@careflow.local`
  - `X-Demo-Role`: one of `BED_COORDINATOR`, `HOUSEKEEPING_SUPERVISOR`, `INSPECTOR`, `OPERATIONS_ADMIN`, `AUDITOR`
- Sensitive endpoints enforce role checks and return `403 Forbidden` for unauthorized roles:
  - `POST /api/v1/cases/{case_id}/approve`: requires `INSPECTOR` or `OPERATIONS_ADMIN`; **never** `HOUSEKEEPING_SUPERVISOR`, `AUDITOR`, or an AI agent.
  - `PATCH /api/v1/work-orders/{work_order_id}`: requires `HOUSEKEEPING_SUPERVISOR` or `OPERATIONS_ADMIN`.
  - Kill switch / queue pause / fault simulation: requires `OPERATIONS_ADMIN`.

---

## 1.1 Implemented Local Workflow Slice

The following endpoints are implemented for the current synthetic demonstration. Role headers are required except for the health check. Demo role headers are not production authentication.

| Method | Path | Description | Allowed Role |
|---|---|---|---|
| `GET` | `/api/v1/beds` | List synthetic beds; supports ward, occupancy, restriction, readiness, and search filters | Any demo role |
| `GET` | `/api/v1/work-orders` | List cleaning jobs; supports status, SLA, ward, and search filters | Any demo role |
| `GET` | `/api/v1/cases` | List workflow cases | Any demo role |
| `GET` | `/api/v1/alerts` | List synthetic alerts; supports severity, status, category, and search filters | Any demo role |
| `POST` | `/api/v1/alerts/{alert_id}/acknowledge` | Acknowledge a new alert | Bed Coordinator, Housekeeping Supervisor, Inspector, Operations Admin |
| `POST` | `/api/v1/alerts/{alert_id}/resolve` | Resolve an acknowledged alert; requires resolution notes | Inspector, Operations Admin |
| `POST` | `/api/v1/events` | Validate a synthetic vacancy event, block missing vacancy/restrictions, or create one idempotent work order | Bed Coordinator, Operations Admin |
| `PATCH` | `/api/v1/work-orders/{work_order_id}` | Move cleaning from Pending to In Progress to Completed | Housekeeping Supervisor, Operations Admin |
| `GET` | `/api/v1/inspections` | View inspection evidence | Any demo role |
| `POST` | `/api/v1/inspections` | Save inspection result and time-limited approval request | Inspector, Operations Admin |
| `POST` | `/api/v1/cases/{case_id}/approve` | Approve readiness, update the mock bed system, and require matching read-back | Inspector, Operations Admin |
| `GET` | `/api/v1/audit-logs` | View append-only workflow audit entries | Any demo role |
| `POST` | `/api/v1/connectors/bed-management/simulate` | Simulate healthy, connector-failure, or read-back-mismatch behavior | Operations Admin |

Alert actions follow `NEW` → `ACKNOWLEDGED` → `RESOLVED`. Resolution requires a non-empty note and both transitions append an audit entry. Repeating or skipping a transition returns `409 Conflict`.

Only endpoints in section 1.1 are implemented in this workflow slice. The tables below describe the wider target API; endpoints not listed in section 1.1 remain planned. Current API validation errors use FastAPI's standard `detail` response; the error envelope below is a target contract.

---

## 2. Shared Event Envelope Schema

Used by `POST /api/v1/events`:

```json
{
  "event_id": "evt-ehr-20261207-0001",
  "source": "mock_ehr",
  "event_type": "PATIENT_DISCHARGE_CONFIRMED",
  "entity_id": "BED-4A-101",
  "occurred_at": "2026-12-07T18:00:00Z",
  "schema_version": "1.0",
  "correlation_id": "7f9a3d52-1a2b-4c3d-9e8f-1234567890ab",
  "payload": {
    "discharge_confirmed": true,
    "physical_vacancy_confirmed": true,
    "cleaning_category": "STANDARD_TERMINAL"
  }
}
```

### Supported `event_type` Values
- `PATIENT_DISCHARGE_CONFIRMED`
- `PHYSICAL_VACANCY_CONFIRMED`
- `BED_RESTRICTION_UPDATED`
- `CLINICAL_REQUEST_ROUTED` (triggers immediate escalation to qualified staff; zero clinical automation)

---

## 3. REST Endpoints

### Health & System Controls
| Method | Path | Description | Auth Role |
|---|---|---|---|
| `GET` | `/api/v1/health` | Service configuration and demonstration disclaimer; current endpoint does not test database readiness | Public (read) |
| `GET` | `/api/v1/connectors/health` | Health status, latency, and simulation mode of `mock_ehr`, `mock_bed_mgmt`, `mock_housekeeping`, `mock_inspection` | Any demo role |
| `POST` | `/api/v1/connectors/{connector_name}/simulate` | Toggle deterministic fault mode (`healthy`, `connector_failure`, `verification_mismatch`, `restriction_conflict`) for demo/testing | `OPERATIONS_ADMIN` |
| `POST` | `/api/v1/system/controls` | Toggle `kill_switch_enabled` or `queue_paused` | `OPERATIONS_ADMIN` |

### Events & Workflow Cases
| Method | Path | Description | Auth Role |
|---|---|---|---|
| `POST` | `/api/v1/events` | Ingest event envelope; validates schema/version, deduplicates `event_id`, creates/updates case | `BED_COORDINATOR`, `OPERATIONS_ADMIN`, system |
| `GET` | `/api/v1/events` | List ingested events with `processing_status` (`ACCEPTED`, `DUPLICATE`, `REJECTED`, `OUT_OF_ORDER`, `PROCESSED`) | Any demo role |
| `GET` | `/api/v1/cases` | List workflow cases with filters (`state`, `exception_type`, `bed_code`) | Any demo role |
| `GET` | `/api/v1/cases/{case_id}` | Full case detail including separated `source_facts` vs `agent_recommendations`, evidence timeline, and transitions | Any demo role |
| `POST` | `/api/v1/cases/{case_id}/process` | Execute/advance LangGraph workflow step for a case (respects kill switch & policy gates) | `BED_COORDINATOR`, `OPERATIONS_ADMIN` |
| `POST` | `/api/v1/cases/{case_id}/escalate` | Manual safe escalation to staff queue | Any operational role |

### Beds & Dashboard KPIs
| Method | Path | Description | Auth Role |
|---|---|---|---|
| `GET` | `/api/v1/dashboard/summary` | KPI counts, SLA metrics, charts series, recent activity (explicitly tagged `is_demonstration_data: true`) | Any demo role |
| `GET` | `/api/v1/beds` | List beds with search & filters (`ward_code`, `occupancy_state`, `restriction_status`, `readiness_status`) | Any demo role |
| `GET` | `/api/v1/beds/{bed_id}` | Detailed bed view with active encounter, work orders, inspections, and cases | Any demo role |

### Housekeeping Work Orders
| Method | Path | Description | Auth Role |
|---|---|---|---|
| `GET` | `/api/v1/work-orders` | List work orders with assigned staff, progress, and SLA status | Any demo role |
| `POST` | `/api/v1/work-orders` | Create work order (delegates through policy gateway + idempotent connector) | `BED_COORDINATOR`, `OPERATIONS_ADMIN` |
| `PATCH` | `/api/v1/work-orders/{work_order_id}` | Update cleaning progress (`PENDING` → `IN_PROGRESS` → `COMPLETED`) | `HOUSEKEEPING_SUPERVISOR`, `OPERATIONS_ADMIN` |

### Inspections & Approvals
| Method | Path | Description | Auth Role |
|---|---|---|---|
| `GET` | `/api/v1/approvals` | List pending and historical approvals with linked inspection evidence | Any demo role |
| `POST` | `/api/v1/inspections` | Submit inspection checklist & evidence for a completed work order | `INSPECTOR` |
| `POST` | `/api/v1/cases/{case_id}/approve` | Authorized staff sign-off; triggers policy-gated readiness write + read-back verification | `INSPECTOR`, `OPERATIONS_ADMIN` |
| `POST` | `/api/v1/approvals/{approval_id}/reject` | Reject inspection with mandatory `rejection_reason`; transitions case to `ESCALATED` / rework | `INSPECTOR` |

### Audit Logs
| Method | Path | Description | Auth Role |
|---|---|---|---|
| `GET` | `/api/v1/audit-logs` | Filterable audit log (`case_id`, `correlation_id`, `event_id`, `action`, `actor`) | Any demo role |

---

## 4. Standard Error Envelope

```json
{
  "error": {
    "code": "POLICY_VIOLATION",
    "message": "Physical vacancy must be confirmed before initiating bed turnover.",
    "correlation_id": "7f9a3d52-1a2b-4c3d-9e8f-1234567890ab",
    "details": {}
  }
}
```
