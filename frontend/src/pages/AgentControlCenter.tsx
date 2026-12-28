import {
  Bot,
  Activity,
  CheckCircle2,
  AlertTriangle,
  Clock,
  Pause,
  ShieldAlert,
} from "lucide-react";
import {
  useAgentsQuery,
  useWorkflowCasesQuery,
  useAgentActivityQuery,
  useAgentExecutionsQuery,
  useSystemControlsQuery,
  useUpdateSystemControlsMutation,
} from "@/api/queries";
import { useAuth } from "@/context/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DisabledButton } from "@/components/ui/DisabledButton";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { WorkflowStateBadge } from "@/components/layout/StatusBadge";
import { hasPermission, getPermissionLabel, getRoleLabel } from "@/lib/permissions";
import type { AgentStatus } from "@/types/agents";

const AGENT_STATUS_CONFIG: Record<AgentStatus, { variant: "neutral" | "teal" | "emerald" | "amber" | "rose"; icon: typeof Activity }> = {
  IDLE: { variant: "neutral", icon: Clock },
  PROCESSING: { variant: "teal", icon: Activity },
  WAITING_APPROVAL: { variant: "amber", icon: Pause },
  WAITING_HOUSEKEEPING: { variant: "amber", icon: Pause },
  ESCALATED: { variant: "amber", icon: AlertTriangle },
  COMPLETED: { variant: "emerald", icon: CheckCircle2 },
  FAILED: { variant: "rose", icon: AlertTriangle },
};

export function AgentControlCenter() {
  const { user } = useAuth();
  const agentsQuery = useAgentsQuery();
  const casesQuery = useWorkflowCasesQuery();
  const activityQuery = useAgentActivityQuery();
  const executionsQuery = useAgentExecutionsQuery();
  const agents = agentsQuery.data;
  const cases = casesQuery.data;
  const activity = activityQuery.data;
  const systemControls = useSystemControlsQuery();
  const updateControls = useUpdateSystemControlsMutation();

  if (!user) {
    return null;
  }

  const canToggleKillSwitch = hasPermission(user.role, "TOGGLE_KILL_SWITCH");
  const canPauseQueue = hasPermission(user.role, "PAUSE_QUEUE");

  if (
    agentsQuery.isLoading ||
    casesQuery.isLoading ||
    activityQuery.isLoading ||
    executionsQuery.isLoading ||
    systemControls.isLoading
  ) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-64 rounded-lg bg-slate-200 animate-pulse" />
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, idx) => (
            <div key={idx} className="h-32 rounded-xl bg-white border border-slate-200 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  if (
    agentsQuery.isError ||
    casesQuery.isError ||
    activityQuery.isError ||
    executionsQuery.isError ||
    systemControls.isError
  ) {
    return (
      <Card className="border-rose-200 bg-rose-50/40">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-rose-800">
            <AlertTriangle className="h-4 w-4" />
            Unable to load agent operations data
          </CardTitle>
          <CardDescription className="text-rose-700">
            The control center could not read current records from the backend.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => {
              agentsQuery.refetch();
              casesQuery.refetch();
              activityQuery.refetch();
              executionsQuery.refetch();
              systemControls.refetch();
            }}
          >
            Retry
          </Button>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">AI Agent Control Center</h1>
          <p className="mt-1 text-sm text-slate-600">
            Review real LangGraph node runs, human approval gates, and operations controls.
          </p>
        </div>
      </div>

      <div className="rounded-xl border border-teal-200 bg-teal-50/60 px-4 py-3 flex items-center gap-2 text-xs text-teal-900">
        <Bot className="h-4 w-4 text-teal-700 shrink-0" />
        <span>
          <strong>LangGraph orchestration:</strong> These persisted workflow runs execute deterministic nodes over existing services. Recommendations are local and advisory; backend policy and human approvals authorize every action. No LLM or live hospital connector is active.
        </span>
      </div>

      <section aria-label="Agent Overview Cards">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {agents?.map((agent) => {
            const config = AGENT_STATUS_CONFIG[agent.status];
            const StatusIcon = config.icon;
            return (
              <Card key={agent.name} className="hover:border-slate-300 transition-colors">
                <CardContent className="p-5">
                  <div className="flex items-start justify-between mb-3">
                    <div className="rounded-lg p-2.5 bg-slate-100">
                      <Bot className="h-5 w-5 text-slate-700" />
                    </div>
                    <Badge variant={config.variant} className="flex items-center gap-1">
                      <StatusIcon className="h-3 w-3" />
                      {agent.status.replace("_", " ")}
                    </Badge>
                  </div>
                  <h3 className="text-sm font-semibold text-slate-900 mb-1">{agent.display_name}</h3>
                  <div className="space-y-1 text-xs text-slate-600">
                    <div className="flex justify-between">
                      <span>Processed:</span>
                      <span className="font-medium">{agent.cases_processed}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>Escalated:</span>
                      <span className="font-medium text-rose-600">{agent.cases_escalated}</span>
                    </div>
                    {agent.last_active_at && (
                      <div className="flex justify-between">
                        <span>Last Active:</span>
                        <span className="font-medium">
                          {new Date(agent.last_active_at).toLocaleTimeString()}
                        </span>
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>LangGraph executions</CardTitle>
          <CardDescription>
            Actual node progress and decisions, saved with PostgreSQL checkpoints.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {executionsQuery.data && executionsQuery.data.length > 0 ? (
            <div className="space-y-3">
              {executionsQuery.data.map((execution) => (
                <div
                  key={execution.id}
                  className="rounded-lg border border-slate-200 bg-slate-50/50 p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">
                        {execution.operation.replace(/_/g, " ")}
                      </span>
                      {execution.bed_code && <Badge variant="navy">{execution.bed_code}</Badge>}
                      {execution.current_node && (
                        <span className="text-xs text-slate-600">
                          Current node: {execution.current_node.replace(/_/g, " ")}
                        </span>
                      )}
                    </div>
                    <Badge
                      variant={
                        execution.status === "FAILED"
                          ? "rose"
                          : execution.status === "WAITING_APPROVAL" ||
                              execution.status === "WAITING_HOUSEKEEPING" ||
                              execution.status === "ESCALATED"
                          ? "amber"
                          : execution.status === "COMPLETED"
                          ? "emerald"
                          : "teal"
                      }
                    >
                      {execution.status.replace(/_/g, " ")}
                    </Badge>
                  </div>
                  <div className="text-xs text-slate-600">
                    <strong>Completed nodes:</strong>{" "}
                    {execution.completed_nodes.length
                      ? execution.completed_nodes.map((node) => node.replace(/_/g, " ")).join(" → ")
                      : "None"}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Started {new Date(execution.started_at).toLocaleString()} · Updated{" "}
                    {new Date(execution.updated_at).toLocaleString()}
                  </div>
                  {execution.decisions.map((decision, index) => (
                    <div key={`${decision.node}-${index}`} className="text-xs text-slate-700">
                      <strong>{decision.node.replace(/_/g, " ")}:</strong> {decision.decision}
                      <span className="ml-2 text-[11px] text-slate-500">
                        {new Date(decision.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                  ))}
                  {execution.error_message && (
                    <div className="rounded bg-rose-50 border border-rose-200 p-2 text-xs text-rose-700">
                      {execution.error_message}
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
              No graph executions recorded yet. Start an authorized workflow action to see node activity here.
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Workflow Cases</CardTitle>
            <CardDescription>Cases and their current responsibility in the workflow</CardDescription>
          </CardHeader>
          <CardContent>
            {cases && cases.length > 0 ? (
              <div className="space-y-3">
                {cases.map((c) => (
                  <div
                    key={c.id}
                    className="rounded-lg border border-slate-200 bg-slate-50/50 p-4 space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-slate-900">{c.case_number}</span>
                        <Badge variant="navy">{c.bed_code}</Badge>
                        <span className="text-xs text-slate-500">{c.ward_code}</span>
                      </div>
                      <WorkflowStateBadge state={c.current_state as any} />
                    </div>
                    <div className="flex items-center justify-between text-xs text-slate-600">
                      <span>
                        <strong>Current Agent:</strong> {c.current_agent?.replace("_", " ") || "None"}
                      </span>
                      {c.requires_human_approval && (
                        <Badge variant="amber">Human Approval Required</Badge>
                      )}
                    </div>
                    <div className="text-xs text-slate-500">
                      Updated: {new Date(c.updated_at).toLocaleString()}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
                No workflow cases recorded.
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Agent Activity Log</CardTitle>
            <CardDescription>Recent agent actions and execution results</CardDescription>
          </CardHeader>
          <CardContent>
            {activity && activity.length > 0 ? (
              <div className="space-y-3">
                {activity.map((act) => (
                  <div
                    key={act.id}
                    className="rounded-lg border border-slate-200 bg-slate-50/50 p-3 space-y-1.5"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-slate-900">{act.agent_name.replace("_", " ")}</span>
                      <Badge
                        variant={
                          act.status === "COMPLETED"
                            ? "emerald"
                            : act.status === "FAILED"
                            ? "rose"
                            : act.status === "WAITING_APPROVAL"
                            || act.status === "WAITING_HOUSEKEEPING"
                            ? "amber"
                            : "neutral"
                        }
                      >
                        {act.status.replace("_", " ")}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-700">{act.action}</p>
                    <div className="flex items-center justify-between text-[11px] text-slate-500">
                      <span>{act.case_number}</span>
                      <span>{new Date(act.timestamp).toLocaleString()}</span>
                    </div>
                    {act.error_message && (
                      <div className="rounded bg-rose-50 border border-rose-200 p-2 text-xs text-rose-700">
                        {act.error_message}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
                No recent agent activity.
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldAlert className="h-5 w-5 text-teal-600" />
            System Controls (Operations Admin)
          </CardTitle>
          <CardDescription>
            Kill switch and queue pause controls for safe manual intervention
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="rounded-lg border border-slate-200 p-4">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-slate-900">Kill Switch</span>
                <Badge variant={systemControls.data?.kill_switch_enabled ? "rose" : "emerald"}>
                  {systemControls.data?.kill_switch_enabled ? "Enabled" : "Disabled"}
                </Badge>
              </div>
              <p className="text-xs text-slate-600 mb-3">
                When enabled, stops all new workflow execution. Existing cases continue to safe states.
              </p>
              {canToggleKillSwitch ? (
                <Button
                  variant="secondary"
                  size="sm"
                  className="text-xs"
                  disabled={updateControls.isPending}
                  onClick={() =>
                    updateControls.mutate({
                      kill_switch_enabled: !systemControls.data?.kill_switch_enabled,
                    })
                  }
                >
                  {systemControls.data?.kill_switch_enabled ? "Disable Kill Switch" : "Enable Kill Switch"}
                </Button>
              ) : (
                <DisabledButton
                  requiredPermission={getPermissionLabel("TOGGLE_KILL_SWITCH")}
                  requiredRole={getRoleLabel("OPERATIONS_ADMIN")}
                  size="sm"
                  variant="secondary"
                  className="text-xs"
                >
                  Enable Kill Switch
                </DisabledButton>
              )}
            </div>
            <div className="rounded-lg border border-slate-200 p-4">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-slate-900">Queue Pause</span>
                <Badge variant={systemControls.data?.queue_paused ? "amber" : "emerald"}>
                  {systemControls.data?.queue_paused ? "Paused" : "Running"}
                </Badge>
              </div>
              <p className="text-xs text-slate-600 mb-3">
                When paused, holds new events in the queue without processing. Existing work continues.
              </p>
              {canPauseQueue ? (
                <Button
                  variant="secondary"
                  size="sm"
                  className="text-xs"
                  disabled={updateControls.isPending}
                  onClick={() =>
                    updateControls.mutate({
                      queue_paused: !systemControls.data?.queue_paused,
                    })
                  }
                >
                  {systemControls.data?.queue_paused ? "Resume Queue" : "Pause Queue"}
                </Button>
              ) : (
                <DisabledButton
                  requiredPermission={getPermissionLabel("PAUSE_QUEUE")}
                  requiredRole={getRoleLabel("OPERATIONS_ADMIN")}
                  size="sm"
                  variant="secondary"
                  className="text-xs"
                >
                  Pause Queue
                </DisabledButton>
              )}
            </div>
          </div>
          {updateControls.isError && (
            <p role="alert" className="mt-3 text-xs text-rose-700">
              {updateControls.error.message}
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
