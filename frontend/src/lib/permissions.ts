import type { DemoRole } from "@/types/careflow";

export type Permission =
  | "CHANGE_BED_OCCUPANCY"
  | "MANAGE_RESTRICTIONS"
  | "CREATE_WORK_ORDER"
  | "ASSIGN_WORK_ORDER"
  | "UPDATE_CLEANING_STATUS"
  | "PERFORM_INSPECTION"
  | "APPROVE_INSPECTION"
  | "CONTROL_AGENT_EXECUTION"
  | "ACKNOWLEDGE_ALERT"
  | "ASSIGN_ALERT"
  | "RESOLVE_ALERT"
  | "RESOLVE_EXCEPTION"
  | "MODIFY_RECORDS"
  | "TOGGLE_KILL_SWITCH"
  | "PAUSE_QUEUE";

const ROLE_PERMISSIONS: Record<DemoRole, Set<Permission>> = {
  BED_COORDINATOR: new Set([
    "CHANGE_BED_OCCUPANCY",
    "MANAGE_RESTRICTIONS",
    "ACKNOWLEDGE_ALERT",
    "ASSIGN_ALERT",
    "MODIFY_RECORDS",
  ]),
  HOUSEKEEPING_SUPERVISOR: new Set([
    "CREATE_WORK_ORDER",
    "ASSIGN_WORK_ORDER",
    "UPDATE_CLEANING_STATUS",
    "ACKNOWLEDGE_ALERT",
    "ASSIGN_ALERT",
  ]),
  INSPECTOR: new Set([
    "PERFORM_INSPECTION",
    "APPROVE_INSPECTION",
    "ACKNOWLEDGE_ALERT",
    "RESOLVE_ALERT",
    "RESOLVE_EXCEPTION",
  ]),
  OPERATIONS_ADMIN: new Set([
    "CHANGE_BED_OCCUPANCY",
    "MANAGE_RESTRICTIONS",
    "CREATE_WORK_ORDER",
    "ASSIGN_WORK_ORDER",
    "UPDATE_CLEANING_STATUS",
    "PERFORM_INSPECTION",
    "APPROVE_INSPECTION",
    "CONTROL_AGENT_EXECUTION",
    "ACKNOWLEDGE_ALERT",
    "ASSIGN_ALERT",
    "RESOLVE_ALERT",
    "RESOLVE_EXCEPTION",
    "MODIFY_RECORDS",
    "TOGGLE_KILL_SWITCH",
    "PAUSE_QUEUE",
  ]),
  AUDITOR: new Set([]), // Read-only
};

const PERMISSION_LABELS: Record<Permission, string> = {
  CHANGE_BED_OCCUPANCY: "Change bed occupancy/vacancy",
  MANAGE_RESTRICTIONS: "Manage bed restrictions",
  CREATE_WORK_ORDER: "Create housekeeping work orders",
  ASSIGN_WORK_ORDER: "Assign work orders to staff",
  UPDATE_CLEANING_STATUS: "Update cleaning status",
  PERFORM_INSPECTION: "Perform inspections",
  APPROVE_INSPECTION: "Approve/reject inspections",
  CONTROL_AGENT_EXECUTION: "Control agent execution",
  ACKNOWLEDGE_ALERT: "Acknowledge alerts",
  ASSIGN_ALERT: "Assign alerts",
  RESOLVE_ALERT: "Resolve alerts",
  RESOLVE_EXCEPTION: "Record staff review and close exceptions",
  MODIFY_RECORDS: "Modify operational records",
  TOGGLE_KILL_SWITCH: "Toggle kill switch",
  PAUSE_QUEUE: "Pause queue",
};

const ROLE_PERMISSION_LABELS: Record<DemoRole, string> = {
  BED_COORDINATOR: "Bed Coordinator",
  HOUSEKEEPING_SUPERVISOR: "Housekeeping Supervisor",
  INSPECTOR: "Inspector",
  OPERATIONS_ADMIN: "Operations Admin",
  AUDITOR: "Auditor (Read-only)",
};

export function hasPermission(role: DemoRole, permission: Permission): boolean {
  return ROLE_PERMISSIONS[role].has(permission);
}

export function getPermissionLabel(permission: Permission): string {
  return PERMISSION_LABELS[permission];
}

export function getRoleLabel(role: DemoRole): string {
  return ROLE_PERMISSION_LABELS[role];
}

export function getRequiredRolesForPermission(permission: Permission): DemoRole[] {
  return Object.entries(ROLE_PERMISSIONS)
    .filter(([_, perms]) => perms.has(permission))
    .map(([role]) => role as DemoRole);
}

export function isReadOnly(role: DemoRole): boolean {
  return role === "AUDITOR";
}
