export type DemoRole =
  | "BED_COORDINATOR"
  | "HOUSEKEEPING_SUPERVISOR"
  | "INSPECTOR"
  | "OPERATIONS_ADMIN"
  | "AUDITOR";

export interface DemoPersona {
  actor: string;
  role: DemoRole;
  displayName: string;
  roleLabel: string;
  scopeSummary: string;
}

export type WorkflowState =
  | "RECEIVED"
  | "VALIDATED"
  | "PLANNED"
  | "AWAITING_APPROVAL"
  | "EXECUTING"
  | "VERIFIED"
  | "RESOLVED"
  | "ESCALATED"
  | "FAILED";

export interface HealthResponse {
  status: string;
  app_name: string;
  environment: string;
  llm_provider: "mock" | "azure_openai" | string;
  policy_version: string;
  demo_auth_enabled: boolean;
  kill_switch_enabled: boolean;
  queue_paused: boolean;
  is_demonstration_data: boolean;
  synthetic_notice: string;
  infrastructure?: {
    api: { status: "healthy" | "degraded" | "unavailable"; message: string };
    database: {
      status: "connected" | "degraded" | "unavailable";
      message: string;
      engine: string;
    };
  };
  simulated_connectors: Record<
    string,
    { status: "healthy" | "degraded" | "unavailable"; message: string; configured_mode?: string }
  >;
  timestamp: string;
}

export interface DashboardKpis {
  total_beds: number;
  active_wards?: number;
  occupied_beds: number;
  confirmed_vacant_beds: number;
  cleaning_pending: number;
  cleaning_in_progress: number;
  awaiting_inspection: number;
  verified_ready_beds: number;
  open_exceptions: number;
  median_vacancy_to_ready_minutes: number | null;
  median_work_order_latency_minutes?: number | null;
  housekeeping_sla_compliance_pct: number | null;
  bed_state_consistency_pct?: number | null;
}

export interface PipelineStageMetric {
  stage: string;
  count: number;
}

export interface TurnoverTrendPoint {
  window: string;
  median_minutes: number;
  sla_compliance_pct: number;
  verified_turnovers: number;
}

export interface WorkflowActivityItem {
  case_id: string;
  case_number: string;
  bed_code: string;
  ward_code: string;
  current_state: WorkflowState;
  current_agent: string;
  authoritative_fact: string;
  ai_recommendation: string;
  policy_decision: string;
  requires_human_approval: boolean;
  correlation_id: string;
  updated_at: string;
}

export interface DashboardSummary {
  is_demonstration_data: true;
  data_source_mode: "live_api" | "synthetic_preview";
  policy_version: string;
  kpis: DashboardKpis;
  pipeline_stages: PipelineStageMetric[];
  turnover_trends: TurnoverTrendPoint[];
  recent_activity: WorkflowActivityItem[];
}
