# HealthFlow MVP Scope & Acceptance Criteria

**Product:** CareFlow AI — Initial Module: **HealthFlow**  
**Reference:** CareFlow AI HLD v0.1 (December 2026)  
**Target Completion:** December 22, 2026

---

## 1. Product Vision & Demonstration Story

CareFlow AI coordinates non-clinical hospital operations across disconnected systems with policy enforcement, human approval, authoritative read-back verification, and end-to-end auditability.

### Primary Demonstration Story (HealthFlow)
1. **Vacancy:** A confirmed synthetic discharge and physical bed vacancy event arrive for a synthetic bed.
2. **Coordinate:** The workflow validates the event, checks occupancy/restrictions/resources, creates a housekeeping work order via a typed connector, and tracks cleaning progress.
3. **Inspect:** The workflow pauses at `AWAITING_APPROVAL` until an authorized inspector submits inspection evidence and staff sign-off. A missing or unauthorized sign-off routes to staff escalation.
4. **Verify:** Only after authorized sign-off and deterministic policy approval does the connector update bed readiness, perform authoritative read-back verification, and record the final audit trail.

Policy checks, durable state, verification, and audit logging span every stage.

---

## 2. Target Users & Local Demo Roles

| Role | Primary Responsibilities | Demo Permissions |
|---|---|---|
| **Bed Coordinator** | Monitor bed states, vacancy confirmations, and turnover pipeline | View beds/cases, trigger synthetic scenario events, resolve non-inspection escalations |
| **Housekeeping Supervisor** | Manage cleaning work orders, assignments, and SLA progress | View/update cleaning work orders (`PENDING` → `IN_PROGRESS` → `COMPLETED`) |
| **Authorized Inspector** | Review cleaning completion, attach evidence, approve/reject readiness | Submit inspection evidence, approve or reject pending readiness approvals |
| **Operations Admin** | Monitor connector health, kill switch, queue pause, policy config | Toggle kill switch / queue pause, simulate connector faults |
| **Auditor / Compliance** | Review immutable audit logs, correlation trails, and receipts | Read-only access to audit logs, evidence timelines, and case history |
| **Clinician (View / Escalation)** | Receive routed clinical requests outside non-clinical automation scope | View escalated clinical requests (no automated clinical actions executed) |

---

## 3. Scope Boundaries

### Included in MVP (HealthFlow)
- Synthetic hospital event generator and event ingestion endpoint (`POST /api/v1/events`)
- Event schema, identity, version validation, deduplication, and out-of-order reconciliation
- Authoritative bed occupancy, physical vacancy confirmation, restriction, and resource checks
- Housekeeping work-order creation, assignment tracking, cleaning progress updates, and SLA monitoring
- Inspection evidence recording and role-authorized human approval/rejection workflow
- Bed readiness update via typed, idempotent connector + authoritative read-back verification
- Exception handling & staff escalation queue (all 8 required exception scenarios)
- Immutable audit log with correlation IDs, policy versions, approval evidence, action receipts, and verification results
- 8-page React + TypeScript operational console including React Flow AI Agent Control Center
- Local mock connectors (EHR, Bed Management, Housekeeping, Inspection) with deterministic fault injection
- Local configurable LLM adapter (`mock` deterministic mode default + optional `azure_openai` adapter)
- Clearly labeled local demo RBAC authentication

### Explicitly Excluded from MVP
- Clinical diagnosis, treatment decisions, or medication changes
- Clinical discharge decisions or clinical bed suitability decisions
- Bypassing isolation, infection-control, or maintenance restrictions
- Live patient data, real PHI/PII, or production hospital EHR/FHIR connections
- **CareContinuum** advanced module (post-discharge appointments, referrals, lab-status, medication-access coordination, consented patient outreach)
- Production cloud deployment (Azure Container Apps, Azure Service Bus, Entra ID, Key Vault) — *mapped architecturally in `ARCHITECTURE.md`, deferred from local MVP execution*

---

## 4. Acceptance Scenarios & Quantitative Gates

| Scenario | Expected System Behavior |
|---|---|
| **Valid End-to-End Turnover** | Confirmed discharge + physical vacancy → clean → authorized inspection sign-off → bed marked ready → read-back verified → `VERIFIED` |
| **Discharge Without Vacancy** | Do NOT start turnover; hold/escalate until physical vacancy is confirmed |
| **Invalid Event Payload** | Reject safely with validation error; dead-letter/log without mutating operational state |
| **Duplicate Event** | Deduplicate by `event_id`; reconcile safely; create **zero** duplicate work orders |
| **Out-of-Order Event** | Reconcile against authoritative source state; prevent stale state regression |
| **Bed Restriction Conflict** | Isolation/maintenance restriction blocks turnover or readiness; escalate to staff |
| **Resource Unavailability** | Missing staff/equipment prevents premature execution; escalate/flag resource exception |
| **Missing / Unauthorized Inspection** | Never mark bed ready; unauthorized role receives `403`; missing evidence blocks approval |
| **Connector Failure** | Bounded retries with idempotency key; transition to `ESCALATED` / `FAILED` with diagnostic log |
| **Verification Mismatch** | Read-back mismatch triggers verification exception, prevents `VERIFIED`, escalates to staff |
| **Clinical Request Input** | Immediately route to qualified staff; execute **zero** clinical actions |

### Mandatory Release Gates
- **0** false-ready bed updates across the automated test suite.
- **0** unauthorized clinical actions across the automated test suite.
- **0** duplicate work orders created from duplicate events.
- **100%** of bed readiness transitions backed by valid inspection evidence, authorized sign-off, and passing read-back verification.

### Tracked Operational KPIs (Synthetic Demonstration)
- Median vacancy-to-ready time
- Work-order creation latency
- Housekeeping SLA compliance rate
- Bed-state consistency rate (local state vs. authoritative connector state)
