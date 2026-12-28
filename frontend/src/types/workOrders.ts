export type CleaningCategory = "STANDARD_TERMINAL" | "ISOLATION_DEEP_CLEAN" | "STAT_TURNOVER";
export type WorkOrderStatus = "PENDING" | "ASSIGNED" | "IN_PROGRESS" | "COMPLETED" | "REWORK_REQUIRED" | "DELAYED" | "CANCELLED";
export type SlaStatus = "ON_TRACK" | "AT_RISK" | "BREACHED";

export interface HousekeepingAssignment {
  staff_id: string;
  staff_name: string;
  role: string;
  assigned_at: string;
  active: boolean;
}

export interface WorkOrder {
  id: string;
  work_order_code: string;
  case_id: string;
  case_number: string;
  bed_id: string;
  bed_code: string;
  ward_code: string;
  external_work_order_id: string | null;
  cleaning_category: CleaningCategory;
  status: WorkOrderStatus;
  sla_due_at: string;
  sla_status: SlaStatus;
  assigned_staff: HousekeepingAssignment[];
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkOrderFilters {
  status?: WorkOrderStatus;
  ward_code?: string;
  sla_status?: SlaStatus;
  search?: string;
}
