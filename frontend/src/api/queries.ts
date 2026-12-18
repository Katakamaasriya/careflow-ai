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
