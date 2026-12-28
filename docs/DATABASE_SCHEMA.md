# CareFlow AI — Database Schema Specification

**Engine:** PostgreSQL 16+  
**ORM / Migrations:** SQLAlchemy 2.x + Alembic  
**Primary Keys:** UUID (`uuid.UUID`, PostgreSQL `UUID(as_uuid=True)`)  
**Timestamps:** UTC `TIMESTAMP WITH TIME ZONE` (`created_at`, `updated_at` on mutable entities)

> **Implementation status:** PostgreSQL persists `hospitals`, configurable `ward_types`, `wards`, `beds`, workflow and audit records, alerts, system controls, LangGraph execution history, and development-only scenario history. Migration `d8a4c1e39b2f` created the `hospital-default` record and backfilled existing operational rows without deleting records. Application ORM reads and writes are currently scoped to that default hospital. Hospital ownership is present on operational records, but hospital membership is not yet attached to authenticated users and PostgreSQL row-level security is not configured. Ward types are database records, not a closed enum. LangGraph's PostgreSQL checkpointer creates its checkpoint tables on first use. The ORM uses string keys for SQLite test compatibility. Some fields and entities below remain HLD targets rather than implemented runtime columns.

---

## 1. Entity Relationship Overview

```text
hospitals 1──* ward_types
    │
    ├──* wards 1──* beds
    │                 │
    │                 └──* workflow_cases 1──* workflow_events
    │
    └──* operational records (work orders, inspections, alerts, audit, agent runs)
```

---

## 2. Normalized Table Definitions

### 2.0 `hospitals` and `ward_types`
`hospitals` owns each configured hospital. Every ward type, ward, bed, and operational/history table has a `hospital_id` foreign key. Existing data is assigned to `hospital-default`. Ward types have a unique `(hospital_id, code)` constraint and can be created or deactivated without changing the ward table schema.

The current demo identity layer has no persistent user or hospital-membership table. The application currently binds every role to `hospital-default`; this is an isolation foundation, not a production multi-hospital identity boundary.

### 2.1 `wards`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `code` | `VARCHAR(32)` | NOT NULL, UNIQUE (e.g., `WARD-MED-4A`) |
| `name` | `VARCHAR(120)` | NOT NULL |
| `ward_type` | `VARCHAR(32)` | NOT NULL, code from the hospital's active `ward_types` |
| `floor` | `VARCHAR(32)` | NOT NULL |
| `department` | `VARCHAR(80)` | NOT NULL |
| `hospital_id` | `VARCHAR(36)` | FK → `hospitals.id`; ward codes are unique within a hospital |
| `building` | `VARCHAR(80)` | NOT NULL, defaults to empty string |
| `restrictions` | `JSON` | NOT NULL, defaults to an empty list |
| `bed_code_prefix` | `VARCHAR(24)` | NOT NULL, bed ID prefix used by the ward sequence |
| `next_bed_number` | `INTEGER` | NOT NULL, next generated bed sequence |
| `bed_number_width` | `INTEGER` | NOT NULL, sequence padding width |
| `active` | `BOOLEAN` | NOT NULL; deactivation retains the ward record |
| `created_at` | `TIMESTAMPTZ` | NOT NULL |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.2 `beds`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `bed_code` | `VARCHAR(32)` | NOT NULL, UNIQUE (generated from prefix, ward code, and sequence) |
| `ward_id` | `UUID` | FK → `wards.id`, NOT NULL, INDEX |
| `hospital_id` | `VARCHAR(36)` | FK → `hospitals.id` |
| `active` | `BOOLEAN` | NOT NULL; deactivation preserves bed and workflow history |
| `room_number` | `VARCHAR(32)` | NOT NULL |
| `occupancy_state` | `VARCHAR(32)` | NOT NULL (`OCCUPIED`, `VACANT`, `RESERVED`) |
| `vacancy_confirmed` | `BOOLEAN` | NOT NULL, DEFAULT `false` |
| `vacancy_confirmed_at` | `TIMESTAMPTZ` | NULL |
| `restriction_status` | `VARCHAR(48)` | NOT NULL, DEFAULT `NONE` (`NONE`, `ISOLATION`, `MAINTENANCE`, `CLINICAL_HOLD`) |
| `restriction_reason` | `TEXT` | NULL |
| `cleaning_status` | `VARCHAR(32)` | NOT NULL, DEFAULT `NOT_STARTED` (`NOT_STARTED`, `PENDING`, `IN_PROGRESS`, `COMPLETED`) |
| `inspection_status` | `VARCHAR(32)` | NOT NULL, DEFAULT `NOT_STARTED` (`NOT_STARTED`, `PENDING`, `APPROVED`, `REJECTED`) |
| `readiness_status` | `VARCHAR(32)` | NOT NULL, DEFAULT `NOT_READY` (`NOT_READY`, `BLOCKED`, `READY`) |
| `authoritative_readiness_status` | `VARCHAR(32)` | NOT NULL, DEFAULT `NOT_READY`; stores mock connector state separately from workflow readiness |
| `last_verified_at` | `TIMESTAMPTZ` | NULL |
| `created_at` | `TIMESTAMPTZ` | NOT NULL |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.3 `encounters` (Synthetic Only)
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `encounter_code` | `VARCHAR(64)` | NOT NULL, UNIQUE (synthetic ID e.g., `ENC-SYN-1001`) |
| `bed_id` | `UUID` | FK → `beds.id`, NOT NULL, INDEX |
| `synthetic_patient_ref` | `VARCHAR(64)` | NOT NULL (non-identifying synthetic token, e.g., `SYN-PAT-001`) |
| `discharge_status` | `VARCHAR(32)` | NOT NULL (`ACTIVE`, `DISCHARGE_PLANNED`, `DISCHARGED`) |
| `discharged_at` | `TIMESTAMPTZ` | NULL |
| `physical_vacancy_confirmed` | `BOOLEAN` | NOT NULL, DEFAULT `false` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.4 `workflow_cases`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `case_number` | `VARCHAR(40)` | NOT NULL, UNIQUE (e.g., `HF-2026-0001`) |
| `bed_id` | `UUID` | FK → `beds.id`, NOT NULL, INDEX |
| `encounter_id` | `UUID` | FK → `encounters.id`, NULL, INDEX |
| `correlation_id` | `UUID` | NOT NULL, INDEX |
| `current_state` | `VARCHAR(32)` | NOT NULL, INDEX (`RECEIVED`, `VALIDATED`, `PLANNED`, `AWAITING_APPROVAL`, `EXECUTING`, `VERIFIED`, `ESCALATED`, `FAILED`) |
| `current_agent` | `VARCHAR(64)` | NULL |
| `policy_version` | `VARCHAR(64)` | NOT NULL |
| `source_facts` | `JSONB` | NOT NULL, DEFAULT `{}` (authoritative source-system snapshot) |
| `agent_recommendations` | `JSONB` | NOT NULL, DEFAULT `{}` (AI proposals, clearly separated from facts) |
| `evidence_references` | `JSONB` | NOT NULL, DEFAULT `[]` |
| `action_receipt` | `JSONB` | NULL |
| `verification_result` | `JSONB` | NULL |
| `exception_type` | `VARCHAR(64)` | NULL (matches 8 exception categories) |
| `exception_reason` | `TEXT` | NULL |
| `requires_human_approval` | `BOOLEAN` | NOT NULL, DEFAULT `true` |
| `completed_at` | `TIMESTAMPTZ` | NULL |
| `created_at` | `TIMESTAMPTZ` | NOT NULL |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.5 `workflow_events`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `event_id` | `VARCHAR(128)` | NOT NULL, UNIQUE (enforces event deduplication) |
| `case_id` | `UUID` | FK → `workflow_cases.id`, NULL, INDEX (NULL if rejected before case creation) |
| `source` | `VARCHAR(64)` | NOT NULL |
| `event_type` | `VARCHAR(64)` | NOT NULL, INDEX |
| `entity_id` | `VARCHAR(128)` | NOT NULL, INDEX |
| `occurred_at` | `TIMESTAMPTZ` | NOT NULL |
| `schema_version` | `VARCHAR(16)` | NOT NULL |
| `correlation_id` | `UUID` | NOT NULL, INDEX |
| `payload` | `JSONB` | NOT NULL |
| `processing_status` | `VARCHAR(32)` | NOT NULL (`ACCEPTED`, `DUPLICATE`, `REJECTED`, `OUT_OF_ORDER`, `PROCESSED`) |
| `rejection_reason` | `TEXT` | NULL |
| `received_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.6 `work_orders`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `work_order_code` | `VARCHAR(48)` | NOT NULL, UNIQUE |
| `case_id` | `UUID` | FK → `workflow_cases.id`, NOT NULL, INDEX |
| `bed_id` | `UUID` | FK → `beds.id`, NOT NULL, INDEX |
| `external_work_order_id` | `VARCHAR(128)` | NULL, UNIQUE |
| `idempotency_key` | `VARCHAR(128)` | NOT NULL, UNIQUE (prevents duplicate external work orders) |
| `cleaning_category` | `VARCHAR(48)` | NOT NULL (`STANDARD_TERMINAL`, `ISOLATION_DEEP_CLEAN`, `STAT_TURNOVER`) |
| `status` | `VARCHAR(32)` | NOT NULL, INDEX (`PENDING`, `ASSIGNED`, `IN_PROGRESS`, `COMPLETED`, `REWORK_REQUIRED`) |
| `sla_due_at` | `TIMESTAMPTZ` | NOT NULL |
| `sla_status` | `VARCHAR(24)` | NOT NULL (`ON_TRACK`, `AT_RISK`, `BREACHED`) |
| `started_at` | `TIMESTAMPTZ` | NULL |
| `completed_at` | `TIMESTAMPTZ` | NULL |
| `created_at` | `TIMESTAMPTZ` | NOT NULL |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.7 `housekeeping_assignments`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `work_order_id` | `UUID` | FK → `work_orders.id`, NOT NULL, INDEX |
| `staff_id` | `VARCHAR(64)` | NOT NULL |
| `staff_name` | `VARCHAR(120)` | NOT NULL; entered by authorized staff, not validated against a staff directory |
| `role` | `VARCHAR(64)` | NOT NULL |
| `assigned_at` | `TIMESTAMPTZ` | NOT NULL |
| `active` | `BOOLEAN` | NOT NULL, DEFAULT `true` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL |

Assignments are persisted as history; reassigning staff deactivates the previous active assignment rather than erasing it.

### 2.8 `inspections`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `case_id` | `UUID` | FK → `workflow_cases.id`, NOT NULL, INDEX |
| `bed_id` | `UUID` | FK → `beds.id`, NOT NULL, INDEX |
| `work_order_id` | `UUID` | FK → `work_orders.id`, NOT NULL, INDEX; multiple inspection records are allowed for corrective-cleaning cycles |
| `inspector_id` | `VARCHAR(64)` | NOT NULL |
| `inspector_name` | `VARCHAR(120)` | NOT NULL |
| `checklist_passed` | `BOOLEAN` | NOT NULL |
| `evidence_notes` | `TEXT` | NOT NULL |
| `evidence_references` | `JSONB` | NOT NULL, DEFAULT `[]` |
| `inspected_at` | `TIMESTAMPTZ` | NOT NULL |
| `created_at` | `TIMESTAMPTZ` | NOT NULL |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.9 `approvals`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `case_id` | `UUID` | FK → `workflow_cases.id`, NOT NULL, INDEX |
| `inspection_id` | `UUID` | FK → `inspections.id`, NULL, INDEX |
| `action_scope` | `VARCHAR(64)` | NOT NULL (`MARK_BED_READY`) |
| `status` | `VARCHAR(32)` | NOT NULL, INDEX (`PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`) |
| `approver_id` | `VARCHAR(64)` | NULL |
| `approver_role` | `VARCHAR(64)` | NULL |
| `approval_evidence` | `JSONB` | NULL |
| `rejection_reason` | `TEXT` | NULL |
| `expires_at` | `TIMESTAMPTZ` | NULL (HLD requirement: approval bound to exact action and expiry) |
| `decided_at` | `TIMESTAMPTZ` | NULL |
| `created_at` | `TIMESTAMPTZ` | NOT NULL |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.10 `audit_logs` (Append-Only)
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `event_id` | `VARCHAR(128)` | NULL, INDEX |
| `correlation_id` | `UUID` | NOT NULL, INDEX |
| `case_id` | `UUID` | FK → `workflow_cases.id`, NULL, INDEX |
| `actor` | `VARCHAR(128)` | NOT NULL |
| `actor_role` | `VARCHAR(64)` | NOT NULL |
| `action` | `VARCHAR(128)` | NOT NULL, INDEX |
| `from_state` | `VARCHAR(32)` | NULL |
| `to_state` | `VARCHAR(32)` | NULL |
| `policy_version` | `VARCHAR(64)` | NOT NULL |
| `approval_evidence` | `JSONB` | NULL |
| `action_receipt` | `JSONB` | NULL |
| `verification_result` | `JSONB` | NULL |
| `details` | `JSONB` | NOT NULL, DEFAULT `{}` (redacted, zero sensitive payloads) |
| `occurred_at` | `TIMESTAMPTZ` | NOT NULL, INDEX |

### 2.11 `connector_logs`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `UUID` | PK |
| `connector_name` | `VARCHAR(64)` | NOT NULL, INDEX (`mock_ehr`, `mock_bed_mgmt`, `mock_housekeeping`, `mock_inspection`) |
| `operation` | `VARCHAR(64)` | NOT NULL |
| `correlation_id` | `UUID` | NOT NULL, INDEX |
| `case_id` | `UUID` | FK → `workflow_cases.id`, NULL, INDEX |
| `idempotency_key` | `VARCHAR(128)` | NULL, INDEX |
| `attempt_number` | `INTEGER` | NOT NULL, DEFAULT `1` |
| `status` | `VARCHAR(32)` | NOT NULL (`SUCCESS`, `FAILED`, `TIMEOUT`, `VERIFICATION_MISMATCH`) |
| `latency_ms` | `INTEGER` | NOT NULL |
| `response_receipt` | `JSONB` | NULL |
| `error_message` | `TEXT` | NULL |
| `created_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.12 `alerts` (Synthetic Demonstration)
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `VARCHAR(36)` | PK |
| `severity` | `VARCHAR(16)` | NOT NULL (`CRITICAL`, `WARNING`, `INFO`), indexed |
| `status` | `VARCHAR(24)` | NOT NULL (`NEW`, `ACKNOWLEDGED`, `RESOLVED`), indexed |
| `title` | `VARCHAR(160)` | NOT NULL |
| `description` | `TEXT` | NOT NULL; synthetic operational details only |
| `category` | `VARCHAR(64)` | NOT NULL, indexed |
| `related_bed_id`, `related_case_id`, `related_work_order_id` | `VARCHAR(36)` | NULL; demonstration references |
| `related_bed_code` | `VARCHAR(32)` | NULL, indexed |
| `acknowledged_by`, `resolved_by` | `VARCHAR(128)` | NULL; demo actor identifiers |
| `acknowledged_at`, `resolved_at` | `TIMESTAMPTZ` | NULL |
| `resolution_notes` | `TEXT` | NULL; required when resolving through the API |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | NOT NULL |

### 2.13 `agent_executions`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `VARCHAR(36)` | PK; one graph invocation |
| `thread_id` | `VARCHAR(36)` | NOT NULL, UNIQUE; LangGraph checkpoint thread |
| `operation`, `status` | `VARCHAR` | NOT NULL; requested action and run state |
| `actor`, `actor_role` | `VARCHAR` | NOT NULL; authenticated demo user and role |
| `case_id` | `VARCHAR(36)` | NULL, FK → `workflow_cases.id` |
| `bed_code` | `VARCHAR(32)` | NULL; affected bed identifier |
| `work_order_id` | `VARCHAR(36)` | NULL, FK → `work_orders.id` |
| `current_node` | `VARCHAR(64)` | NULL; active or failed graph node |
| `completed_nodes`, `decisions` | `JSON` | NOT NULL; completed nodes and timestamped advisory decisions |
| `error_message` | `TEXT` | NULL; surfaced graph failure |
| `started_at`, `updated_at` | `TIMESTAMPTZ` | NOT NULL |
| `completed_at` | `TIMESTAMPTZ` | NULL until the graph finishes |

### 2.14 `demo_scenario_executions`
| Column | Type | Constraints / Notes |
|---|---|---|
| `id` | `VARCHAR(36)` | PK |
| `scenario_key`, `module`, `title` | `VARCHAR` | Scenario catalog identity and display labels |
| `outcome` | `VARCHAR(24)` | `PASSED` or `FAILED` after actual backend execution |
| `actor`, `actor_role` | `VARCHAR` | Authenticated demo persona that started the scenario |
| `expected_result` | `TEXT` | Catalog acceptance outcome |
| `actual_result` | `JSON` | Observed result and relevant operation evidence |
| `bed_code` | `VARCHAR(32)` | NULL or affected synthetic bed |
| `case_id`, `work_order_id` | `VARCHAR(36)` | Nullable foreign keys to linked workflow records |
| `created_at` | `TIMESTAMPTZ` | Persisted execution time |

---

## 3. Seed Data Plan (`app/db/seed.py`)
- **4 Wards** (e.g., `MED-4A`, `SURG-3B`, `CARD-2C`, `ISO-5D`)
- **16 Synthetic Beds** spanning all states (`OCCUPIED`, `VACANT`, `ISOLATION`, `MAINTENANCE`, `PENDING` cleaning, `IN_PROGRESS` cleaning, `AWAITING_APPROVAL`, `READY`, and an open `ESCALATED` exception)
- **Representative Synthetic Workflow Cases**, Work Orders, Housekeeping Assignments, Inspections, Approvals, and Audit Logs so every dashboard card and UI screen renders realistic demonstration data immediately on first startup.
