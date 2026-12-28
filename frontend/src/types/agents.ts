export type AgentStatus =
  | "IDLE"
  | "PROCESSING"
  | "WAITING_APPROVAL"
  | "WAITING_HOUSEKEEPING"
  | "ESCALATED"
  | "COMPLETED"
  | "FAILED";
export type AgentName = "INTAKE_VALIDATION" | "BED_RESOURCE" | "HOUSEKEEPING" | "SAFETY_VERIFICATION";

export interface Agent {
  name: AgentName;
  display_name: string;
  status: AgentStatus;
  last_active_at: string | null;
  cases_processed: number;
  cases_escalated: number;
}

export interface WorkflowCase {
  id: string;
  case_number: string;
  bed_code: string;
  ward_code: string;
  current_state: string;
  current_agent: AgentName | null;
  requires_human_approval: boolean;
  created_at: string;
  updated_at: string;
}

export interface AgentActivity {
  id: string;
  agent_name: AgentName;
  case_id?: string | null;
  case_number: string | null;
  action: string;
  status: string;
  timestamp: string;
  error_message: string | null;
}

export interface AgentExecution {
  id: string;
  operation: string;
  status: string;
  actor: string;
  actor_role: string;
  case_id: string | null;
  bed_code: string | null;
  work_order_id: string | null;
  current_node: string | null;
  completed_nodes: string[];
  decisions: Array<{
    node: string;
    decision: string;
    timestamp: string;
  }>;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
  updated_at: string;
}
