export type OccupancyState = "OCCUPIED" | "VACANT" | "RESERVED";
export type RestrictionStatus = "NONE" | "ISOLATION" | "MAINTENANCE" | "CLINICAL_HOLD";
export type CleaningStatus = "NOT_STARTED" | "PENDING" | "IN_PROGRESS" | "COMPLETED";
export type InspectionStatus = "NOT_STARTED" | "PENDING" | "APPROVED" | "REJECTED";
export type ReadinessStatus = "NOT_READY" | "BLOCKED" | "READY";
export type WardType = string;

export interface Bed {
  id: string;
  bed_code: string;
  ward_id: string;
  ward_code: string;
  ward_name: string;
  ward_type?: WardType;
  active?: boolean;
  room_number: string;
  occupancy_state: OccupancyState;
  vacancy_confirmed: boolean;
  vacancy_confirmed_at: string | null;
  restriction_status: RestrictionStatus;
  restriction_reason: string | null;
  cleaning_status: CleaningStatus;
  inspection_status: InspectionStatus;
  readiness_status: ReadinessStatus;
  last_verified_at: string | null;
  active_encounter_id: string | null;
  active_case_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface BedFilters {
  ward_code?: string;
  ward_id?: string;
  ward_type?: WardType;
  occupancy_state?: OccupancyState;
  restriction_status?: RestrictionStatus;
  cleaning_status?: CleaningStatus;
  inspection_status?: InspectionStatus;
  readiness_status?: ReadinessStatus;
  search?: string;
  include_inactive?: boolean;
}
