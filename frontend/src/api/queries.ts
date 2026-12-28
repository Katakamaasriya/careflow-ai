import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/api/client";
import type { DashboardSummary, DemoRole, HealthResponse } from "@/types/careflow";
import type { Bed, BedFilters } from "@/types/beds";
import type { WorkOrder, WorkOrderFilters } from "@/types/workOrders";
import type { Agent, WorkflowCase, AgentActivity, AgentExecution } from "@/types/agents";
import type { Alert, AlertFilters } from "@/types/alerts";

export interface WardSummary {
  id: string;
  code: string;
  name: string;
  ward_type: string;
  floor: string;
  department: string;
  building: string;
  restrictions: string[];
  bed_code_prefix: string;
  bed_number_width: number;
  active: boolean;
  total_beds: number;
  occupied_beds: number;
  vacant_beds: number;
  unavailable_beds: number;
  ready_beds: number;
}

export interface WardTypeSummary {
  id: string;
  code: string;
  name: string;
  active: boolean;
}

export interface WardInput {
  code: string;
  name: string;
  ward_type: string;
  floor: string;
  department: string;
  building: string;
  restrictions: string[];
  bed_code_prefix: string;
  bed_number_width: number;
}

export interface BedAdminResult {
  id: string;
  bed_code: string;
  ward_id: string;
  ward_code: string;
  ward_name: string;
  ward_type: string;
  room_number: string;
  active: boolean;
}

export interface DemoScenarioExecution {
  id: string;
  scenario_key: string;
  module: string;
  title: string;
  outcome: "PASSED" | "FAILED";
  actor: string;
  actor_role: DemoRole;
  expected_result: string;
  actual_result: Record<string, unknown>;
  bed_code: string | null;
  case_id: string | null;
  work_order_id: string | null;
  created_at: string;
}

export interface DemoScenario {
  key: string;
  module: string;
  title: string;
  kind: "success" | "exception";
  roles: DemoRole[];
  starting_conditions: string;
  expected_result: string;
  last_execution: DemoScenarioExecution | null;
}

export interface DemoScenariosResponse {
  scenarios: DemoScenario[];
  executions: DemoScenarioExecution[];
}

export interface WorkOrderCreateInput {
  bed_id: string;
  cleaning_category: WorkOrder["cleaning_category"];
  idempotency_key: string;
}

export interface WorkOrderAssignmentInput {
  workOrderId: string;
  staff_id: string;
  staff_name: string;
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
      queryClient.invalidateQueries({ queryKey: ["ward-types"] }),
      queryClient.invalidateQueries({ queryKey: ["exceptions"] }),
      queryClient.invalidateQueries({ queryKey: ["agents"] }),
      queryClient.invalidateQueries({ queryKey: ["agent-activity"] }),
      queryClient.invalidateQueries({ queryKey: ["agent-executions"] }),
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

export function useCreateWorkOrderMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async (request: WorkOrderCreateInput) => {
      const { data } = await apiClient.post<WorkOrder>("/work-orders", request);
      return data;
    },
    onSuccess: refresh,
  });
}

export function useAssignWorkOrderMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async ({ workOrderId, staff_id, staff_name }: WorkOrderAssignmentInput) => {
      const { data } = await apiClient.post<WorkOrder>(
        `/work-orders/${workOrderId}/assign`,
        { staff_id, staff_name }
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
      const { data } = await apiClient.get<DashboardSummary>("/dashboard/summary");
      return { ...data, data_source_mode: "live_api" };
    },
    staleTime: 15_000,
  });
}

export function useBedsQuery(filters?: BedFilters) {
  return useQuery<Bed[]>({
    queryKey: ["beds", filters],
    queryFn: async () => {
      const { data } = await apiClient.get<Bed[]>("/beds", { params: filters });
      return data;
    },
    staleTime: 30_000,
  });
}

export function useWardsQuery(includeInactive = false) {
  return useQuery<WardSummary[]>({
    queryKey: ["wards", includeInactive],
    queryFn: async () => {
      const { data } = await apiClient.get<WardSummary[]>("/wards", {
        params: includeInactive ? { include_inactive: true } : undefined,
      });
      return data;
    },
    staleTime: 30_000,
  });
}

export function useWardTypesQuery(includeInactive = false) {
  return useQuery<WardTypeSummary[]>({
    queryKey: ["ward-types", includeInactive],
    queryFn: async () => {
      const { data } = await apiClient.get<WardTypeSummary[]>("/ward-types", {
        params: includeInactive ? { include_inactive: true } : undefined,
      });
      return data;
    },
    staleTime: 60_000,
  });
}

export function useCreateWardMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async (ward: WardInput) => {
      const { data } = await apiClient.post<WardSummary>("/wards", ward);
      return data;
    },
    onSuccess: refresh,
  });
}

export function useUpdateWardMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async ({
      wardId,
      changes,
    }: {
      wardId: string;
      changes: Partial<WardInput> & { active?: boolean };
    }) => {
      const { data } = await apiClient.patch<WardSummary>(`/wards/${wardId}`, changes);
      return data;
    },
    onSuccess: refresh,
  });
}

export function useCreateWardTypeMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { code: string; name: string }) => {
      const { data } = await apiClient.post<WardTypeSummary>("/ward-types", input);
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["ward-types"] }),
  });
}

export function useUpdateWardTypeMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      wardTypeId,
      name,
      active,
    }: {
      wardTypeId: string;
      name?: string;
      active?: boolean;
    }) => {
      const { data } = await apiClient.patch<WardTypeSummary>(
        `/ward-types/${wardTypeId}`,
        { name, active }
      );
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["ward-types"] }),
  });
}

export function useCreateBedAdminMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async (input: { ward_id: string; room_number: string }) => {
      const { data } = await apiClient.post<BedAdminResult>("/beds", input);
      return data;
    },
    onSuccess: refresh,
  });
}

export function useUpdateBedAdminMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async ({
      bedId,
      changes,
    }: {
      bedId: string;
      changes: { ward_id?: string; room_number?: string };
    }) => {
      const { data } = await apiClient.patch<BedAdminResult>(`/beds/${bedId}`, changes);
      return data;
    },
    onSuccess: refresh,
  });
}

export function useDeactivateBedMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async (bedId: string) => {
      const { data } = await apiClient.post<BedAdminResult>(
        `/beds/${bedId}/deactivate`
      );
      return data;
    },
    onSuccess: refresh,
  });
}

export function useDemoScenariosQuery() {
  return useQuery<DemoScenariosResponse>({
    queryKey: ["demo-scenarios"],
    queryFn: async () => {
      const { data } = await apiClient.get<DemoScenariosResponse>("/demo/scenarios");
      return data;
    },
  });
}

export function useRunDemoScenarioMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (scenarioKey: string) => {
      const { data } = await apiClient.post<DemoScenarioExecution>(
        `/demo/scenarios/${scenarioKey}/run`
      );
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries(),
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

export function useUpdateBedRestrictionMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async ({
      bedId,
      restrictionStatus,
      restrictionReason,
    }: {
      bedId: string;
      restrictionStatus: "NONE" | "ISOLATION" | "MAINTENANCE" | "CLINICAL_HOLD";
      restrictionReason?: string;
    }) => {
      const { data } = await apiClient.patch<Bed>(
        `/beds/${bedId}/restriction`,
        {
          restriction_status: restrictionStatus,
          restriction_reason: restrictionReason,
        }
      );
      return data;
    },
    onSuccess: refresh,
  });
}

export function useUpdateBedOccupancyMutation() {
  const refresh = useRefreshWorkflowData();
  return useMutation({
    mutationFn: async ({
      bedId,
      occupancyState,
      vacancyConfirmed,
    }: {
      bedId: string;
      occupancyState: "OCCUPIED" | "VACANT" | "RESERVED";
      vacancyConfirmed: boolean;
    }) => {
      const { data } = await apiClient.patch<Bed>(
        `/beds/${bedId}/occupancy`,
        {
          occupancy_state: occupancyState,
          vacancy_confirmed: vacancyConfirmed,
        }
      );
      return data;
    },
    onSuccess: refresh,
  });
}

export function useWorkOrdersQuery(filters?: WorkOrderFilters) {
  return useQuery<WorkOrder[]>({
    queryKey: ["work-orders", filters],
    queryFn: async () => {
      const { data } = await apiClient.get<WorkOrder[]>("/work-orders", { params: filters });
      return data;
    },
    staleTime: 30_000,
  });
}

export function useAgentsQuery() {
  return useQuery<Agent[]>({
    queryKey: ["agents"],
    queryFn: async () => {
      const { data } = await apiClient.get<Agent[]>("/agents");
      return data;
    },
    staleTime: 30_000,
  });
}

export function useWorkflowCasesQuery() {
  return useQuery<WorkflowCase[]>({
    queryKey: ["workflow-cases"],
    queryFn: async () => {
      const { data } = await apiClient.get<WorkflowCase[]>("/cases");
      return data;
    },
    staleTime: 30_000,
  });
}

export function useAgentActivityQuery() {
  return useQuery<AgentActivity[]>({
    queryKey: ["agent-activity"],
    queryFn: async () => {
      const { data } = await apiClient.get<AgentActivity[]>("/agents/activity");
      return data;
    },
    staleTime: 30_000,
  });
}

export function useAgentExecutionsQuery() {
  return useQuery<AgentExecution[]>({
    queryKey: ["agent-executions"],
    queryFn: async () => {
      const { data } = await apiClient.get<AgentExecution[]>("/agents/executions");
      return data;
    },
    staleTime: 5_000,
    refetchInterval: 10_000,
  });
}

export function useAlertsQuery(filters?: AlertFilters) {
  return useQuery<Alert[]>({
    queryKey: ["alerts", filters],
    queryFn: async () => {
      const { data } = await apiClient.get<Alert[]>("/alerts", { params: filters });
      return data;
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
    mutationFn: async ({
      caseId,
      resolutionNotes,
    }: {
      caseId: string;
      resolutionNotes: string;
    }) => {
      const { data } = await apiClient.post<{ id: string }>(
        `/exceptions/${caseId}/resolve`,
        { resolution_notes: resolutionNotes }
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
