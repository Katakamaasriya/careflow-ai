export type AlertSeverity = "CRITICAL" | "WARNING" | "INFO";
export type AlertStatus = "NEW" | "ACKNOWLEDGED" | "RESOLVED";

export interface Alert {
  id: string;
  severity: AlertSeverity;
  status: AlertStatus;
  title: string;
  description: string;
  category: string;
  related_bed_id: string | null;
  related_bed_code: string | null;
  related_case_id: string | null;
  related_work_order_id: string | null;
  acknowledged_by: string | null;
  acknowledged_at: string | null;
  resolved_by: string | null;
  resolved_at: string | null;
  resolution_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface AlertFilters {
  severity?: AlertSeverity;
  status?: AlertStatus;
  category?: string;
  search?: string;
}
