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
  useResetDemoMutation,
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
  COMPLETED: { variant: "emerald", icon: CheckCircle2 },
  FAILED: { variant: "rose", icon: AlertTriangle },
};

export function AgentControlCenter() {
  const { user } = useAuth();
  const { data: agents, isLoading: agentsLoading } = useAgentsQuery();
  const { data: cases, isLoading: casesLoading } = useWorkflowCasesQuery();
  const { data: activity, isLoading: activityLoading } = useAgentActivityQuery();
  const systemControls = useSystemControlsQuery();
  const updateControls = useUpdateSystemControlsMutation();
  const resetDemo = useResetDemoMutation();

  if (!user) {
    return null;
  }

  const canToggleKillSwitch = hasPermission(user.role, "TOGGLE_KILL_SWITCH");
  const canPauseQueue = hasPermission(user.role, "PAUSE_QUEUE");

  if (agentsLoading || casesLoading || activityLoading) {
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

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">AI Agent Control Center</h1>
          <p className="mt-1 text-sm text-slate-600">
            Inspect the 4-node LangGraph orchestration flow, evidence references, human approval gates, and kill switch controls.
          </p>
        </div>
      </div>

      <div className="rounded-xl border border-teal-200 bg-teal-50/60 px-4 py-3 flex items-center gap-2 text-xs text-teal-900">
        <Bot className="h-4 w-4 text-teal-700 shrink-0" />
        <span>
          <strong>Logical Agents:</strong> These are workflow architecture components, not independent services. AI recommendations are advisory only; deterministic policy authorizes all actions.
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

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Active Workflow Cases</CardTitle>
            <CardDescription>Current cases progressing through the agent pipeline</CardDescription>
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
                No active workflow cases.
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
          {(canToggleKillSwitch || canPauseQueue) && (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div>
                <p className="text-sm font-medium text-slate-900">Repeatable demo data</p>
                <p className="text-xs text-slate-600">Reset 16 synthetic beds and 4 wards without changing app configuration.</p>
              </div>
              {canToggleKillSwitch ? (
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={resetDemo.isPending}
                  onClick={() => resetDemo.mutate()}
                >
                  {resetDemo.isPending ? "Resetting..." : "Reset Demo Data"}
                </Button>
              ) : null}
            </div>
          )}
          {resetDemo.isSuccess && (
            <p role="status" className="mt-3 text-xs text-emerald-700">
              Demo reset complete: {resetDemo.data.beds} beds across {resetDemo.data.wards} wards.
            </p>
          )}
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
