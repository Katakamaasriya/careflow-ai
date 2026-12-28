# CareFlow AI — API Contract (v1)

**Base URL:** `/api/v1`  
**Content-Type:** `application/json`  
**Authentication:** `X-Demo-Actor` + `X-Demo-Role` in the current local environment only (non-production).

---

## 1. Local Demo Authentication & RBAC

For the MVP, CareFlow AI uses a **clearly labeled local demo authentication mechanism** (`DEMO_AUTH_ENABLED=true`) rather than production Entra ID/OIDC:

- Local development clients pass demo role headers (the frontend login selects one of the local test roles):
  - `X-Demo-Actor`: e.g. `demo.inspector@careflow.local`
  - `X-Demo-Role`: one of `BED_COORDINATOR`, `HOUSEKEEPING_SUPERVISOR`, `INSPECTOR`, `OPERATIONS_ADMIN`, `AUDITOR`
- Sensitive endpoints enforce role checks and return `403 Forbidden` for unauthorized roles:
  - `POST /api/v1/cases/{case_id}/approve`: requires `INSPECTOR` or `OPERATIONS_ADMIN`; **never** `HOUSEKEEPING_SUPERVISOR`, `AUDITOR`, or an AI agent.
  - `PATCH /api/v1/work-orders/{work_order_id}`: requires `HOUSEKEEPING_SUPERVISOR` or `OPERATIONS_ADMIN`.
  - Kill switch / queue pause: requires `OPERATIONS_ADMIN`; fault simulation is also gated by `DEBUG=true`.

---

## 1.1 Implemented Local Workflow

The endpoints below are implemented for the current synthetic demonstration. All authenticated roles may read operational data; write actions are role-checked by the backend. Demo role headers are not production authentication.

| Method | Path | Description | Allowed Role |
|---|---|---|---|
| `GET` | `/api/v1/beds` | List active beds with ward, occupancy, restriction, cleaning, inspection, readiness, and search filters; `include_inactive=true` is Operations Admin only | Any role |
| `GET` | `/api/v1/wards` | List active wards and database-derived bed counts; `include_inactive=true` is Operations Admin only | Any role |
| `GET` | `/api/v1/ward-types` | List configurable active ward types; Operations Admin may request inactive entries | Any role |
| `POST` / `PATCH` | `/api/v1/ward-types[/{ward_type_id}]` | Create or rename/deactivate a hospital-owned ward type | Operations Admin |
| `POST` / `PATCH` | `/api/v1/wards[/{ward_id}]` | Create/edit/deactivate a ward, including type, building, floor, restrictions, and bed numbering convention | Operations Admin |
| `POST` | `/api/v1/beds` | Add a persistent bed; server generates the bed ID from ward prefix, ward code, and sequence; new beds are never marked READY | Operations Admin |
| `PATCH` | `/api/v1/beds/{bed_id}` | Edit room details or transfer to another active ward; transfers are audited and blocked during active workflows | Operations Admin |
| `POST` | `/api/v1/beds/{bed_id}/deactivate` | Deactivate without deleting historical workflow records; blocked during active workflows | Operations Admin |
| `GET` | `/api/v1/dashboard/summary` | Database-derived dashboard metrics and recent workflow activity | Any demo role |
| `GET` | `/api/v1/work-orders` | List work orders, assignments, progress, and SLA status | Any demo role |
| `POST` | `/api/v1/events` | Validate and record a synthetic event; valid vacancy events stop at `VALIDATED` and do not create a work order | Bed Coordinator, Operations Admin |
| `PATCH` | `/api/v1/beds/{bed_id}/confirm-vacancy` | Confirm physical vacancy for an occupied unrestricted bed | Bed Coordinator, Operations Admin |
| `PATCH` | `/api/v1/beds/{bed_id}/restriction` | Set or clear a bed restriction with an audit entry | Bed Coordinator, Operations Admin |
| `PATCH` | `/api/v1/beds/{bed_id}/occupancy` | Correct occupancy while no turnover case is active; VACANT requires confirmed vacancy | Bed Coordinator, Operations Admin |
| `POST` | `/api/v1/work-orders` | Create an idempotent cleaning work order after vacancy confirmation | Housekeeping Supervisor, Operations Admin |
| `POST` | `/api/v1/work-orders/{work_order_id}/assign` | Record a staff assignment; the staff directory is not integrated or validated yet | Housekeeping Supervisor, Operations Admin |
| `PATCH` | `/api/v1/work-orders/{work_order_id}` | Update cleaning from Pending/Assigned/Rework to In Progress, then Completed | Housekeeping Supervisor, Operations Admin |
| `GET` | `/api/v1/inspections` | View inspection evidence and results | Any demo role |
| `POST` | `/api/v1/inspections` | Record passed or failed inspection evidence; failed results require corrective cleaning | Inspector, Operations Admin |
| `POST` | `/api/v1/cases/{case_id}/approve` | Verify final readiness through the mock connector and authoritative read-back | Inspector, Operations Admin |
| `GET` | `/api/v1/alerts` | List and filter alerts | Any demo role |
| `POST` | `/api/v1/alerts/{alert_id}/acknowledge` | Acknowledge a new alert without resolving it | Bed Coordinator, Housekeeping Supervisor, Inspector, Operations Admin |
| `POST` | `/api/v1/alerts/{alert_id}/resolve` | Resolve an acknowledged alert with resolution notes | Inspector, Operations Admin |
| `GET` | `/api/v1/exceptions` | List escalated and failed workflow cases | Any demo role |
| `POST` | `/api/v1/exceptions/{case_id}/resolve` | Close an exception after human review with resolution notes; does not make the bed ready | Inspector, Operations Admin |
| `GET` | `/api/v1/audit-logs` | View workflow and administrative audit entries | Any demo role |
| `GET` | `/api/v1/agents`, `/api/v1/agents/activity`, `/api/v1/agents/executions` | View graph-node status, decisions, timestamps, failures, and persisted LangGraph runs | Any demo role |
| `GET` / `PATCH` | `/api/v1/system/controls` | Read controls / update kill switch and queue pause | Any demo role / Operations Admin |
| `POST` | `/api/v1/connectors/bed-management/simulate` | Set deterministic mock connector mode; available only when `DEBUG=true` | Operations Admin (development only) |
| `GET` | `/api/v1/health` | Check API status, PostgreSQL connectivity, and separate mock connector statuses | Public (read) |
| `GET` | `/api/v1/demo/scenarios` | Development-only scenario catalog and execution results (`DEBUG=true`) | Any role (development only) |
| `POST` | `/api/v1/demo/scenarios/{scenario_key}/run` | Execute a development-only synthetic scenario (`DEBUG=true`) | Scenario-specific roles |
| `POST` | `/api/v1/demo/reset` | Restore development seed records; unavailable when `DEBUG=false` | Operations Admin (development only) |

Location administration and operational records carry `hospital_id`. The current application forces ORM reads and writes into `hospital-default`; it does not yet resolve hospital membership from an authenticated user. Do not treat this as production multi-hospital authorization. The development scenario and connector fault controls are hidden from normal navigation and return 404 when `DEBUG=false`.

Alert actions follow `NEW` → `ACKNOWLEDGED` → `RESOLVED`. Resolution requires a non-empty note and both transitions append an audit entry. Critical alerts are not resolved by acknowledgement. Repeating or skipping a transition returns `409 Conflict`.

The tables below describe wider target API details; endpoints not listed in section 1.1 remain planned. Current API validation errors use FastAPI's standard `detail` response; the error envelope below is a target contract.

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
- `CLINICAL_REQUEST_ROUTED` (triggers immediate escalation to qualified staff; zero clinical automation)

---

## 3. Wider API Target (Planned Unless Listed in Section 1.1)

### Health & System Controls
| Method | Path | Description | Auth Role |
|---|---|---|---|
| `GET` | `/api/v1/health` | Service configuration, PostgreSQL connectivity, and separate simulated connector status | Public (read) |
| `GET` | `/api/v1/connectors/health` | Planned per-connector health status; current `/api/v1/health` reports API status only | Any demo role |
| `POST` | `/api/v1/connectors/{connector_name}/simulate` | Toggle deterministic fault mode (`healthy`, `connector_failure`, `verification_mismatch`, `restriction_conflict`) for demo/testing | `OPERATIONS_ADMIN` |
| `PATCH` | `/api/v1/system/controls` | Toggle `kill_switch_enabled` or `queue_paused` | `OPERATIONS_ADMIN` |

### Events & Workflow Cases
| Method | Path | Description | Auth Role |
|---|---|---|---|
| `POST` | `/api/v1/events` | Validate and record event; valid vacancy case waits for Housekeeping to create the work order | `BED_COORDINATOR`, `OPERATIONS_ADMIN` |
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
| `POST` | `/api/v1/work-orders` | Create work order with vacancy, restriction, and idempotency checks | `HOUSEKEEPING_SUPERVISOR`, `OPERATIONS_ADMIN` |
| `PATCH` | `/api/v1/work-orders/{work_order_id}` | Update cleaning progress, including corrective cleaning | `HOUSEKEEPING_SUPERVISOR`, `OPERATIONS_ADMIN` |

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
