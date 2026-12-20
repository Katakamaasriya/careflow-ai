import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import { SYNTHETIC_DASHBOARD_SUMMARY } from "@/data/syntheticDashboard";
import { SYNTHETIC_BEDS } from "@/data/syntheticBeds";
import { SYNTHETIC_WORK_ORDERS } from "@/data/syntheticWorkOrders";
import { SYNTHETIC_AGENTS, SYNTHETIC_WORKFLOW_CASES, SYNTHETIC_AGENT_ACTIVITY } from "@/data/syntheticAgents";
import { SYNTHETIC_ALERTS } from "@/data/syntheticAlerts";
import type { DashboardSummary, HealthResponse } from "@/types/careflow";
import type { Bed, BedFilters } from "@/types/beds";
import type { WorkOrder, WorkOrderFilters } from "@/types/workOrders";
import type { Agent, WorkflowCase, AgentActivity } from "@/types/agents";
import type { Alert, AlertFilters } from "@/types/alerts";

export interface WardSummary {
  id: string;
  code: string;
  name: string;
  ward_type: "GENERAL" | "SPECIAL" | "ICU" | "SEMI_PRIVATE";
  floor: string;
  department: string;
  total_beds: number;
  occupied_beds: number;
  ready_beds: number;
}

interface TurnoverEventInput {
  event_id: string;
  source: "mock_bed_mgmt";
  event_type: "PATIENT_DISCHARGE_CONFIRMED";
  entity_id: string;
  occurred_at: string;
  schema_version: "1.0";
  correlation_id: string;
  payload: {
    discharge_confirmed: true;
    physical_vacancy_confirmed: true;
    cleaning_category: "STANDARD_TERMINAL";
  };
}

interface EventResult {
  duplicate: boolean;
  case_id: string | null;
  case_number: string | null;
  current_state: string | null;
  exception_type: string | null;
  exception_reason: string | null;
  work_order_id: string | null;
}

interface Inspection {
  id: string;
  case_id: string;
  work_order_id: string;
  inspector_id: string;
  checklist_passed: boolean;
  evidence_notes: string;
  inspected_at: string;
}

interface InspectionInput {
  work_order_id: string;
  checklist_passed: boolean;
  evidence_notes: string;
}

interface ReadinessApproval {
  case_id: string;
  current_state: string;
  readiness_status: string;
  verified: boolean;
  verification_message: string;
}

function useRefreshWorkflowData() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["beds"] }),
      queryClient.invalidateQueries({ queryKey: ["work-orders"] }),
      queryClient.invalidateQueries({ queryKey: ["workflow-cases"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] }),
      queryClient.invalidateQueries({ queryKey: ["inspections"] }),
      queryClient.invalidateQueries({ queryKey: ["wards"] }),
      queryClient.invalidateQueries({ queryKey: ["exceptions"] }),
      queryClient.invalidateQueries({ queryKey: ["agents"] }),
      queryClient.invalidateQueries({ queryKey: ["agent-activity"] }),
      queryClient.invalidateQueries({ queryKey: ["audit-logs"] }),
    ]);
}

export function useHealthQuery() {
  return useQuery<HealthResponse>({
    queryKey: ["health"],
    queryFn: async () => {
      const { data } = await apiClient.get<HealthResponse>("/health");
      return data;
    },
    retry: 1,
    staleTime: 15_000,
  });
}

export function useCreateTurnoverMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async (event: TurnoverEventInput) => {
      const { data } = await apiClient.post<EventResult>("/events", event);
      return data;
    },
    onSuccess: refresh,
  });
}

export function useUpdateWorkOrderMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async ({
      workOrderId,
      status,
    }: {
      workOrderId: string;
      status: "IN_PROGRESS" | "COMPLETED";
    }) => {
      const { data } = await apiClient.patch<WorkOrder>(
        `/work-orders/${workOrderId}`,
        { status }
      );
      return data;
    },
    onSuccess: refresh,
  });
}

export function useInspectionsQuery() {
  return useQuery<Inspection[]>({
    queryKey: ["inspections"],
    queryFn: async () => {
      const { data } = await apiClient.get<Inspection[]>("/inspections");
      return data;
    },
    staleTime: 15_000,
  });
}

export function useSubmitInspectionMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async (inspection: InspectionInput) => {
      const { data } = await apiClient.post<Inspection>("/inspections", inspection);
      return data;
    },
    onSuccess: refresh,
  });
}

export function useApproveReadinessMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async (caseId: string) => {
      const { data } = await apiClient.post<ReadinessApproval>(
        `/cases/${caseId}/approve`
      );
      return data;
    },
    onSuccess: refresh,
  });
}

export function useDashboardSummaryQuery() {
  return useQuery<DashboardSummary>({
    queryKey: ["dashboard-summary"],
    queryFn: async () => {
      try {
        const { data } = await apiClient.get<DashboardSummary>("/dashboard/summary");
        return { ...data, data_source_mode: "live_api" };
      } catch {
        return SYNTHETIC_DASHBOARD_SUMMARY;
      }
    },
    staleTime: 15_000,
  });
}

export function useBedsQuery(filters?: BedFilters) {
  return useQuery<Bed[]>({
    queryKey: ["beds", filters],
    queryFn: async () => {
      try {
        const { data } = await apiClient.get<Bed[]>("/beds", { params: filters });
        return data;
      } catch {
        let filtered = [...SYNTHETIC_BEDS];
        if (filters?.ward_code) {
          filtered = filtered.filter((b) => b.ward_code === filters.ward_code);
        }
        if (filters?.ward_type) {
          filtered = filtered.filter(
            (b) =>
              (b.ward_type ?? (b.ward_code === "MED-4A" ? "GENERAL" : b.ward_code === "ISO-5D" ? "SPECIAL" : b.ward_code === "ICU-3A" ? "ICU" : "SEMI_PRIVATE")) === filters.ward_type
          );
        }
        if (filters?.occupancy_state) {
          filtered = filtered.filter((b) => b.occupancy_state === filters.occupancy_state);
        }
        if (filters?.restriction_status) {
          filtered = filtered.filter((b) => b.restriction_status === filters.restriction_status);
        }
        if (filters?.readiness_status) {
          filtered = filtered.filter((b) => b.readiness_status === filters.readiness_status);
        }
        if (filters?.search) {
          const search = filters.search.toLowerCase();
          filtered = filtered.filter(
            (b) =>
              b.bed_code.toLowerCase().includes(search) ||
              b.ward_code.toLowerCase().includes(search) ||
              b.room_number.toLowerCase().includes(search)
          );
        }
        return filtered;
      }
    },
    staleTime: 30_000,
  });
}

export function useWardsQuery() {
  return useQuery<WardSummary[]>({
    queryKey: ["wards"],
    queryFn: async () => {
      const { data } = await apiClient.get<WardSummary[]>("/wards");
      return data;
    },
    staleTime: 30_000,
  });
}

export function useConfirmVacancyMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async (bedId: string) => {
      const { data } = await apiClient.patch<Bed>(`/beds/${bedId}/confirm-vacancy`, {
        confirmed: true,
      });
      return data;
    },
    onSuccess: refresh,
  });
}

export function useWorkOrdersQuery(filters?: WorkOrderFilters) {
  return useQuery<WorkOrder[]>({
    queryKey: ["work-orders", filters],
    queryFn: async () => {
      try {
        const { data } = await apiClient.get<WorkOrder[]>("/work-orders", { params: filters });
        return data;
      } catch {
        let filtered = [...SYNTHETIC_WORK_ORDERS];
        if (filters?.status) {
          filtered = filtered.filter((wo) => wo.status === filters.status);
        }
        if (filters?.ward_code) {
          filtered = filtered.filter((wo) => wo.ward_code === filters.ward_code);
        }
        if (filters?.sla_status) {
          filtered = filtered.filter((wo) => wo.sla_status === filters.sla_status);
        }
        if (filters?.search) {
          const search = filters.search.toLowerCase();
          filtered = filtered.filter(
            (wo) =>
              wo.work_order_code.toLowerCase().includes(search) ||
              wo.bed_code.toLowerCase().includes(search) ||
              wo.case_number.toLowerCase().includes(search)
          );
        }
        return filtered;
      }
    },
    staleTime: 30_000,
  });
}

export function useAgentsQuery() {
  return useQuery<Agent[]>({
    queryKey: ["agents"],
    queryFn: async () => {
      try {
        const { data } = await apiClient.get<Agent[]>("/agents");
        return data;
      } catch {
        return SYNTHETIC_AGENTS;
      }
    },
    staleTime: 30_000,
  });
}

export function useWorkflowCasesQuery() {
  return useQuery<WorkflowCase[]>({
    queryKey: ["workflow-cases"],
    queryFn: async () => {
      try {
        const { data } = await apiClient.get<WorkflowCase[]>("/cases");
        return data;
      } catch {
        return SYNTHETIC_WORKFLOW_CASES;
      }
    },
    staleTime: 30_000,
  });
}

export function useAgentActivityQuery() {
  return useQuery<AgentActivity[]>({
    queryKey: ["agent-activity"],
    queryFn: async () => {
      try {
        const { data } = await apiClient.get<AgentActivity[]>("/agents/activity");
        return data;
      } catch {
        return SYNTHETIC_AGENT_ACTIVITY;
      }
    },
    staleTime: 30_000,
  });
}

export function useAlertsQuery(filters?: AlertFilters) {
  return useQuery<Alert[]>({
    queryKey: ["alerts", filters],
    queryFn: async () => {
      try {
        const { data } = await apiClient.get<Alert[]>("/alerts", { params: filters });
        return data;
      } catch {
        let filtered = [...SYNTHETIC_ALERTS];
        if (filters?.severity) {
          filtered = filtered.filter((a) => a.severity === filters.severity);
        }
        if (filters?.status) {
          filtered = filtered.filter((a) => a.status === filters.status);
        }
        if (filters?.category) {
          filtered = filtered.filter((a) => a.category === filters.category);
        }
        if (filters?.search) {
          const search = filters.search.toLowerCase();
          filtered = filtered.filter(
            (a) =>
              a.title.toLowerCase().includes(search) ||
              a.description.toLowerCase().includes(search) ||
              (a.related_bed_code && a.related_bed_code.toLowerCase().includes(search))
          );
        }
        return filtered;
      }
    },
    staleTime: 30_000,
  });
}

export function useAcknowledgeAlertMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (alertId: string) => {
      const { data } = await apiClient.post<Alert>(`/alerts/${alertId}/acknowledge`);
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["alerts"] }),
  });
}

export function useResolveAlertMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      alertId,
      resolutionNotes,
    }: {
      alertId: string;
      resolutionNotes: string;
    }) => {
      const { data } = await apiClient.post<Alert>(`/alerts/${alertId}/resolve`, {
        resolution_notes: resolutionNotes,
      });
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["alerts"] }),
  });
}

export interface SystemControls {
  kill_switch_enabled: boolean;
  queue_paused: boolean;
  updated_by: string | null;
}

export function useSystemControlsQuery() {
  return useQuery<SystemControls>({
    queryKey: ["system-controls"],
    queryFn: async () => {
      const { data } = await apiClient.get<SystemControls>("/system/controls");
      return data;
    },
  });
}

export function useUpdateSystemControlsMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (update: Partial<SystemControls>) => {
      const { data } = await apiClient.patch<SystemControls>("/system/controls", update);
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["system-controls"] }),
  });
}

export interface ExceptionResult {
  id: string;
  case_number: string;
  bed_code: string;
  current_state: string;
  exception_type: string | null;
  exception_reason: string | null;
  correlation_id: string;
  updated_at: string;
}

export function useExceptionsQuery() {
  return useQuery<ExceptionResult[]>({
    queryKey: ["exceptions"],
    queryFn: async () => {
      const { data } = await apiClient.get<ExceptionResult[]>("/exceptions");
      return data;
    },
  });
}

export function useResolveExceptionMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (caseId: string) => {
      const { data } = await apiClient.post<{ id: string }>(
        `/exceptions/${caseId}/resolve`
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exceptions"] });
      queryClient.invalidateQueries({ queryKey: ["workflow-cases"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      queryClient.invalidateQueries({ queryKey: ["audit-logs"] });
    },
  });
}

export interface AuditEntry {
  id: number;
  case_id: string | null;
  correlation_id: string;
  actor: string;
  actor_role: string;
  action: string;
  from_state: string | null;
  to_state: string | null;
  policy_version: string;
  details: Record<string, unknown>;
  occurred_at: string;
}

export function useAuditLogsQuery(search?: string) {
  return useQuery<AuditEntry[]>({
    queryKey: ["audit-logs", search],
    queryFn: async () => {
      const { data } = await apiClient.get<AuditEntry[]>("/audit-logs");
      if (!search) return data;
      const term = search.toLowerCase();
      return data.filter((row) =>
        [
          row.action,
          row.actor,
          row.actor_role,
          row.correlation_id,
          row.case_id,
        ].some((value) => String(value ?? "").toLowerCase().includes(term))
      );
    },
  });
}

export function useResetDemoMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await apiClient.post<{ reset: boolean; beds: number; wards: number }>(
        "/demo/reset"
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries();
    },
  });
}

export function useConnectorSimulationMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      mode: "healthy" | "verification_mismatch" | "connector_failure"
    ) => {
      const { data } = await apiClient.post<{ mode: string }>(
        "/connectors/bed-management/simulate",
        { mode }
      );
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["audit-logs"] }),
  });
}
