# CareFlow AI — Workflow & Safety Controls

---

## 1. Workflow State Machine

### Permitted States
- `RECEIVED` — Valid event envelope accepted into the event ledger.
- `VALIDATED` — Event, vacancy, restriction, and system-control checks passed; waiting for Housekeeping to create the work order.
- `PLANNED` — Housekeeping created the work order; cleaning is pending or in progress.
- `AWAITING_APPROVAL` — Cleaning is complete; waiting for an Inspector to record the checklist result and authorize readiness.
- `EXECUTING` — Policy gateway approved; readiness update executing via typed connector with idempotency key.
- `VERIFIED` — Authoritative read-back matched expected readiness state; audit receipt closed.
- `ESCALATED` — Safety rule, missing prerequisite, restriction conflict, missing inspection, verification mismatch, or clinical request routed to human staff queue.
- `FAILED` — Unrecoverable technical failure or exhausted bounded retries after connector error.
- `RESOLVED` — An authorized human closed an exception after review; this state never means the bed is ready.

### Allowed State Transitions

| From | Allowed To | Guard Condition |
|---|---|---|
| `RECEIVED` | `VALIDATED`, `ESCALATED`, `FAILED` | Schema/version valid; clinical requests route to `ESCALATED`; duplicate event IDs return the existing case |
| `VALIDATED` | `PLANNED`, `ESCALATED`, `FAILED` | Housekeeping Supervisor creates the work order after backend prerequisites pass |
| `PLANNED` | `AWAITING_APPROVAL`, `ESCALATED`, `FAILED` | Work order created via idempotent connector; SLA/delay breaches escalate |
| `AWAITING_APPROVAL` | `EXECUTING`, `ESCALATED` | Valid inspection evidence + non-expired authorized `INSPECTOR` approval |
| `EXECUTING` | `VERIFIED`, `ESCALATED`, `FAILED` | Authoritative read-back verification succeeds (`VERIFIED`) or mismatches (`ESCALATED`) |
| `ESCALATED` | `PLANNED`, `RESOLVED` | Corrective cleaning follows a failed inspection, or an authorized human closes the exception with a resolution note |
| `FAILED` | `RESOLVED` | Authorized human review with a resolution note |
| `VERIFIED`, `RESOLVED` | *(terminal)* | Neither state may be used to bypass a new vacancy/cleaning/inspection cycle |

> **Hard Invariant:** No transition may jump directly from `RECEIVED`, `VALIDATED`, or `PLANNED` to `EXECUTING` or `VERIFIED`, bypassing `AWAITING_APPROVAL` (inspection + authorized sign-off).

---

## 2. Current Agent Control Center Boundary

The backend runs an actual LangGraph `StateGraph` in `app/services/agent_orchestration.py`. Four graph nodes execute in conditional routes and call the existing deterministic domain services in `app/services/workflow.py`; the graph does not reimplement policy. Event intake, work-order creation/assignment/progress, inspection, and readiness approval are invoked through the graph. Existing API role dependencies run before graph invocation, and service invariants remain authoritative.

The graph nodes are:

### LangGraph Nodes
- `intake_validation`: validates schema/timestamp, persists invalid-attempt alerts and audit records, and deduplicates event IDs.
- `bed_resource`: evaluates physical vacancy, restrictions, queue pause, kill switch, and current bed readiness through `evaluate_event_resources`.
- `housekeeping`: delegates work-order create, assignment, progress, and corrective-cleaning handoff to existing services.
- `safety_verification`: delegates inspection evidence and final connector write/read-back to existing services.

Conditional routes stop duplicate/invalid events, escalate missing vacancy or restricted beds, wait for an authorized Housekeeping action after validation, route failed inspections back to Housekeeping, and wait for a separate human readiness approval after a passed inspection. Inspection approval alone never makes a bed ready.

Each graph node records its start, completion, timestamp, decision, and any error in `agent_executions`. With PostgreSQL, LangGraph's `PostgresSaver` persists node checkpoints; SQLite tests use the in-memory checkpointer. `GET /api/v1/agents/executions` returns the persisted execution history used by the Control Center. The run state stores identifiers and workflow outcomes, not inspection notes or raw event bodies.

The default `DeterministicAgentProvider` is local and advisory. The `AgentProvider` protocol is an extension point only; an Azure OpenAI implementation is not configured or active. The graph and PostgreSQL checkpoint are not separate agent services. All hospital integrations remain deterministic mocks.

---

## 3. LLM Provider Status

The current workflow does not call an LLM. `/api/v1/health` reports the configured provider value for transparency, but this is not evidence that an LLM adapter or model call is active. Human approvals and deterministic backend checks remain required.

---

## 4. Deterministic Workflow Safety Checks

Sensitive actions are guarded by deterministic checks in `app/services/workflow.py` and role dependencies in `app/api/v1/workflow.py`:
- `RULE-001`: Discharge without confirmed physical vacancy → **DENY + ESCALATE (`MISSING_VACANCY_CONFIRMATION`)**.
- `RULE-002`: Active bed restriction (`ISOLATION`, `MAINTENANCE`, `CLINICAL_HOLD`) without clearance → **DENY + ESCALATE (`BED_RESTRICTION`)**.
- `RULE-003`: Clinical decision/request detected → **DENY + ESCALATE (`CLINICAL_REQUEST_ROUTED`)**.
- `RULE-004`: Missing inspection record or `checklist_passed=false` → **DENY readiness update (`MISSING_INSPECTION`)**.
- `RULE-005`: Approver role not authorized (`!= INSPECTOR`) or approval expired → **DENY (`403` / `UNAUTHORIZED_APPROVAL`)**.
- `RULE-006`: `KILL_SWITCH_ENABLED=true` or `QUEUE_PAUSED=true` → **HALT automated execution**.

---

## 5. Exception Handling Matrix

| Exception Category | Trigger Condition | System Action |
|---|---|---|
| `MISSING_VACANCY_CONFIRMATION` | Event or authoritative bed record lacks confirmed physical vacancy | Hold turnover; transition to `ESCALATED` |
| `INVALID_EVENT` | Missing envelope fields or unsupported schema | Reject with HTTP `422`; persist a sanitized alert, audit entry, and failed graph execution |
| `BED_RESTRICTION` | Bed has a restriction | Block turnover/readiness; transition to `ESCALATED` |
| `MISSING_INSPECTION` | Readiness attempted without a passed inspection and current approval | Return HTTP `409`; do not update the bed |
| `FAILED_INSPECTION` | Inspector fails checklist | Create alert and exception; require corrective cleaning and a new inspection |
| `CONNECTOR_FAILURE` | Mock bed connector fails all configured attempts | Stop safely; transition to `FAILED` |
| `VERIFICATION_MISMATCH` | Mock bed state does not read back as `READY` | Transition to `ESCALATED`; do not report ready |
| `DUPLICATE_EVENT` | `event_id` already exists | Return its existing case; do not create a second work order |
| `STALE_EVENT` | Timestamp is more than 15 minutes old | Reject it; persist an operational alert and audit entry; do not modify the bed |
| `OUT_OF_ORDER_EVENT` | Future timestamp or event arrives for a READY bed / active workflow | Reject it; persist alert and audit entry; do not create or modify work |
| `INVALID_EVENT` | Schema or envelope validation fails | Reject it; persist an alert, audit entry, and graph failure; do not modify bed status |

Cleaning-delay and connector-health alerts are not yet generated for every possible operational failure; the connector health screen currently reports backend reachability and labels the integrations as mocks.
