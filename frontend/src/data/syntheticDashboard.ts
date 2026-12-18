import type { DashboardSummary } from "@/types/careflow";

export const SYNTHETIC_DASHBOARD_SUMMARY: DashboardSummary = {
  is_demonstration_data: true,
  data_source_mode: "synthetic_preview",
  policy_version: "healthflow-policy-v1.0.0",
  kpis: {
    total_beds: 16,
    occupied_beds: 5,
    confirmed_vacant_beds: 9,
    cleaning_pending: 2,
    cleaning_in_progress: 2,
    awaiting_inspection: 2,
    verified_ready_beds: 2,
    open_exceptions: 2,
    median_vacancy_to_ready_minutes: 38,
    housekeeping_sla_compliance_pct: 94.2,
  },
  pipeline_stages: [
    { stage: "Occupied", count: 5 },
    { stage: "Cleaning Pending", count: 2 },
    { stage: "In Progress", count: 2 },
    { stage: "Awaiting Inspection", count: 2 },
    { stage: "Verified Ready", count: 2 },
    { stage: "Escalated / Blocked", count: 2 },
    { stage: "Unconfirmed Discharge", count: 1 },
  ],
  turnover_trends: [
    { window: "08:00", median_minutes: 44, sla_compliance_pct: 90, verified_turnovers: 3 },
    { window: "10:00", median_minutes: 41, sla_compliance_pct: 92, verified_turnovers: 5 },
    { window: "12:00", median_minutes: 39, sla_compliance_pct: 94, verified_turnovers: 6 },
    { window: "14:00", median_minutes: 36, sla_compliance_pct: 96, verified_turnovers: 4 },
    { window: "16:00", median_minutes: 38, sla_compliance_pct: 94, verified_turnovers: 5 },
  ],
  recent_activity: [
    {
      case_id: "5d3e0a11-7d8c-4b2a-9f10-100000000001",
      case_number: "HF-2026-0101",
      bed_code: "BED-4A-101",
      ward_code: "MED-4A",
      current_state: "VERIFIED",
      current_agent: "Safety & Verification",
      authoritative_fact:
        "Physical vacancy confirmed; inspector sign-off recorded; bed management read-back matched READY.",
      ai_recommendation:
        "Recommended STANDARD_TERMINAL turnover plan; executed after authorized sign-off.",
      policy_decision: "ALLOW — Read-back verification passed",
      requires_human_approval: false,
      correlation_id: "7f9a3d52-1a2b-4c3d-9e8f-000000000101",
      updated_at: "2026-12-10T17:45:00Z",
    },
    {
      case_id: "5d3e0a11-7d8c-4b2a-9f10-100000000002",
      case_number: "HF-2026-0102",
      bed_code: "BED-3B-204",
      ward_code: "SURG-3B",
      current_state: "AWAITING_APPROVAL",
      current_agent: "Safety & Verification",
      authoritative_fact:
        "Cleaning work order WO-2026-042 marked COMPLETED; awaiting authorized inspector sign-off.",
      ai_recommendation:
        "Pre-check complete; readiness update staged pending human inspection evidence.",
      policy_decision: "HOLD — RULE-004 requires authorized inspector approval",
      requires_human_approval: true,
      correlation_id: "7f9a3d52-1a2b-4c3d-9e8f-000000000102",
      updated_at: "2026-12-10T17:52:00Z",
    },
    {
      case_id: "5d3e0a11-7d8c-4b2a-9f10-100000000003",
      case_number: "HF-2026-0103",
      bed_code: "BED-5D-502",
      ward_code: "ISO-5D",
      current_state: "ESCALATED",
      current_agent: "Bed & Resource",
      authoritative_fact:
        "Bed carries active ISOLATION restriction in mock_bed_mgmt; turnover blocked.",
      ai_recommendation:
        "Suggested ISOLATION_DEEP_CLEAN only after infection-control clearance.",
      policy_decision: "DENY — RULE-002 active restriction blocks automated turnover",
      requires_human_approval: true,
      correlation_id: "7f9a3d52-1a2b-4c3d-9e8f-000000000103",
      updated_at: "2026-12-10T17:38:00Z",
    },
    {
      case_id: "5d3e0a11-7d8c-4b2a-9f10-100000000004",
      case_number: "HF-2026-0104",
      bed_code: "BED-2C-308",
      ward_code: "CARD-2C",
      current_state: "PLANNED",
      current_agent: "Housekeeping",
      authoritative_fact:
        "Discharge & physical vacancy confirmed; work order WO-2026-043 IN_PROGRESS (SLA on track).",
      ai_recommendation:
        "Assigned STAT_TURNOVER priority based on synthetic ward demand.",
      policy_decision: "ALLOW — Work order created with idempotency key",
      requires_human_approval: false,
      correlation_id: "7f9a3d52-1a2b-4c3d-9e8f-000000000104",
      updated_at: "2026-12-10T17:58:00Z",
    },
    {
      case_id: "5d3e0a11-7d8c-4b2a-9f10-100000000005",
      case_number: "HF-2026-0105",
      bed_code: "BED-4A-107",
      ward_code: "MED-4A",
      current_state: "ESCALATED",
      current_agent: "Bed & Resource",
      authoritative_fact:
        "EHR discharge logged without physical_vacancy_confirmed=true.",
      ai_recommendation:
        "Hold turnover until bedside physical vacancy confirmation arrives.",
      policy_decision: "DENY — RULE-001 discharge alone insufficient",
      requires_human_approval: true,
      correlation_id: "7f9a3d52-1a2b-4c3d-9e8f-000000000105",
      updated_at: "2026-12-10T17:20:00Z",
    },
  ],
};
