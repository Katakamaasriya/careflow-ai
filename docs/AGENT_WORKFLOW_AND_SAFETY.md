# CareFlow AI — LangGraph Agent Workflow & Safety Controls

---

## 1. Workflow State Machine

### Permitted States
- `RECEIVED` — Valid event envelope accepted into ledger.
- `VALIDATED` — Intake & Validation checks passed (schema, identity, version, deduplication, authoritative status).
- `PLANNED` — Bed & resource checks passed; cleaning task planned & work order created.
- `AWAITING_APPROVAL` — Cleaning completed or readiness action queued; waiting for authorized inspection evidence & human sign-off.
- `EXECUTING` — Policy gateway approved; readiness update executing via typed connector with idempotency key.
- `VERIFIED` — Authoritative read-back matched expected readiness state; audit receipt closed.
- `ESCALATED` — Safety rule, missing prerequisite, restriction conflict, missing inspection, verification mismatch, or clinical request routed to human staff queue.
- `FAILED` — Unrecoverable technical failure or exhausted bounded retries after connector error.

### Allowed State Transitions

| From | Allowed To | Guard Condition |
|---|---|---|
| `RECEIVED` | `VALIDATED`, `ESCALATED`, `FAILED` | Schema/version valid; out-of-order or clinical request routes to `ESCALATED` |
| `VALIDATED` | `PLANNED`, `ESCALATED`, `FAILED` | Physical vacancy confirmed, no blocking restriction, resources available |
| `PLANNED` | `AWAITING_APPROVAL`, `ESCALATED`, `FAILED` | Work order created via idempotent connector; SLA/delay breaches escalate |
| `AWAITING_APPROVAL` | `EXECUTING`, `ESCALATED` | Valid inspection evidence + non-expired authorized `INSPECTOR` approval |
| `EXECUTING` | `VERIFIED`, `ESCALATED`, `FAILED` | Authoritative read-back verification succeeds (`VERIFIED`) or mismatches (`ESCALATED`) |
| `ESCALATED` | `VALIDATED`, `PLANNED`, `AWAITING_APPROVAL`, `FAILED` | Authorized staff resolution / manual reconciliation only |
| `VERIFIED` | *(terminal)* | Immutable closure; never regresses silently |
| `FAILED` | `ESCALATED` | Manual recovery runbook / staff review |

> **Hard Invariant:** No transition may jump directly from `RECEIVED`, `VALIDATED`, or `PLANNED` to `EXECUTING` or `VERIFIED`, bypassing `AWAITING_APPROVAL` (inspection + authorized sign-off).

---

## 2. LangGraph Logical Agents (Single Graph, 4 Nodes)

Implemented as 4 logical nodes inside a single deterministic-guarded `StateGraph`:

### Node 1: `intake_validation_agent`
- **Responsibilities:** Validate shared event envelope, schema version (`1.0`), event identity (`event_id`), authoritative event status from `mock_ehr`, duplicate detection, and out-of-order detection.
- **Deterministic Checks:** Reject invalid schemas; deduplicate `event_id`; route `CLINICAL_REQUEST_ROUTED` immediately to `ESCALATED`.

### Node 2: `bed_resource_agent`
- **Responsibilities:** Query authoritative `mock_bed_mgmt` state; verify **both** discharge confirmation and physical vacancy confirmation; check `restriction_status` (`ISOLATION`, `MAINTENANCE`, `CLINICAL_HOLD`); check housekeeping staff/equipment resource availability.
- **Structured Output:** Populates `source_facts` (authoritative) separately from `agent_recommendations` (e.g., recommended cleaning category & priority).

### Node 3: `housekeeping_agent`
- **Responsibilities:** Prepare permitted cleaning plan (`STANDARD_TERMINAL`, `ISOLATION_DEEP_CLEAN`, `STAT_TURNOVER`), pass through Deterministic Policy Gateway, create work order via `mock_housekeeping` using deterministic `idempotency_key`, assign synthetic staff, and monitor SLA progress.
- **Pause Point:** Once cleaning finishes (`COMPLETED`), opens an `Approval` record (`PENDING`) and transitions case to `AWAITING_APPROVAL`.

### Node 4: `safety_verification_agent`
- **Responsibilities:** Enforce non-negotiable constraints before readiness update:
  1. Kill switch & queue pause check.
  2. Inspection checklist & evidence present (`mock_inspection`).
  3. Authorized `INSPECTOR` approval present and non-expired.
  4. Re-check bed restrictions have not changed since planning.
  5. Execute idempotent `mark_bed_ready` write on `mock_bed_mgmt`.
  6. Perform authoritative **read-back verification** (`get_bed_state`).
  7. Record `action_receipt`, `verification_result`, and immutable `audit_logs` entry.

---

## 3. Configurable LLM Provider Adapter (`app/agents/llm_provider.py`)

- **`LLM_PROVIDER=mock` (Default):** Deterministic structured proposal generator returning schema-valid Pydantic objects (`CleaningRecommendation`, `EscalationSummary`) with zero network calls and zero Azure credentials required.
- **`LLM_PROVIDER=azure_openai`:** Uses `AzureChatOpenAI` with `.with_structured_output(...)` enforced against Pydantic models, treating all external event text as untrusted input wrapped in explicit delimiters and never granting tool execution authority directly to the LLM.

---

## 4. Deterministic Policy Gateway (`app/policy/gateway.py`)

Every sensitive decision executes pure deterministic Python policy rules stamped with `POLICY_VERSION`:
- `RULE-001`: Discharge without confirmed physical vacancy → **DENY + ESCALATE (`MISSING_VACANCY_CONFIRMATION`)**.
- `RULE-002`: Active bed restriction (`ISOLATION`, `MAINTENANCE`, `CLINICAL_HOLD`) without clearance → **DENY + ESCALATE (`BED_RESTRICTION`)**.
- `RULE-003`: Clinical decision/request detected → **DENY + ESCALATE (`CLINICAL_REQUEST_ROUTED`)**.
- `RULE-004`: Missing inspection record or `checklist_passed=false` → **DENY readiness update (`MISSING_INSPECTION`)**.
- `RULE-005`: Approver role not authorized (`!= INSPECTOR`) or approval expired → **DENY (`403` / `UNAUTHORIZED_APPROVAL`)**.
- `RULE-006`: `KILL_SWITCH_ENABLED=true` or `QUEUE_PAUSED=true` → **HALT automated execution**.

---

## 5. Exception Handling Matrix (All 8 Required Categories)

| Exception Category | Trigger Condition | System Action |
|---|---|---|
| `MISSING_VACANCY_CONFIRMATION` | Discharge event lacks `physical_vacancy_confirmed=true` | Hold turnover; transition to `ESCALATED` |
| `INVALID_EVENT` | Missing envelope fields or unsupported `schema_version` | Reject HTTP `422`; log rejected event & audit entry |
| `BED_RESTRICTION` | Bed has `ISOLATION`, `MAINTENANCE`, or `CLINICAL_HOLD` | Block turnover/readiness; escalate to coordinator |
| `RESOURCE_UNAVAILABLE` | No available housekeeping staff/equipment in mock roster | Escalate to housekeeping supervisor |
| `MISSING_INSPECTION` | Attempt to mark bed ready without valid inspection + sign-off | Block write; transition/keep `AWAITING_APPROVAL` or `ESCALATED` |
| `CONNECTOR_FAILURE` | Mock connector returns 5xx/timeout beyond bounded retries | Log `connector_logs`; transition to `ESCALATED` / `FAILED` |
| `VERIFICATION_MISMATCH` | Authoritative read-back state != `READY` after write | Raise verification exception; transition to `ESCALATED` |
| `DUPLICATE_EVENT` | `event_id` already exists in `workflow_events` | Return existing case/status; zero duplicate work orders |
