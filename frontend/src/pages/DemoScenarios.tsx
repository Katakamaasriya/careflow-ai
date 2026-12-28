import { AlertTriangle, CheckCircle2, FlaskConical, RotateCcw, XCircle } from "lucide-react";
import { Link } from "react-router-dom";
import {
  useDemoScenariosQuery,
  useResetDemoMutation,
  useRunDemoScenarioMutation,
} from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";
import { getRoleLabel } from "@/lib/permissions";

export function DemoScenarios() {
  const { user } = useAuth();
  const scenariosQuery = useDemoScenariosQuery();
  const runScenario = useRunDemoScenarioMutation();
  const resetDemo = useResetDemoMutation();
  const hasExecution = (scenariosQuery.data?.executions.length ?? 0) > 0;
  const isAdmin = user?.role === "OPERATIONS_ADMIN";
  const modules = [...new Set(scenariosQuery.data?.scenarios.map((scenario) => scenario.module) ?? [])];

  function resetSyntheticData() {
    if (window.confirm("Reset only synthetic demo records? Unrelated operational records are preserved.")) {
      resetDemo.mutate();
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Demo Scenarios</h1>
          <p className="mt-1 max-w-3xl text-sm text-slate-600">
            Run real backend workflows against synthetic records. Each run uses the selected role
            and existing policy checks; reset the demo data before starting another scenario.
          </p>
        </div>
        {isAdmin && (
          <Button
            variant="secondary"
            size="sm"
            disabled={resetDemo.isPending}
            onClick={resetSyntheticData}
          >
            <RotateCcw className="h-4 w-4" />
            {resetDemo.isPending ? "Resetting..." : "Reset synthetic demo"}
          </Button>
        )}
      </header>

      <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
        One scenario may run per reset cycle to prevent duplicate work orders, inspections, or alerts.
        The reset is restricted to synthetic demo records and is available to Operations Admin.
      </div>

      {scenariosQuery.isError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          Could not load demo scenarios: {scenariosQuery.error.message}
        </div>
      )}
      {runScenario.isError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          Scenario request failed: {runScenario.error.message}
        </div>
      )}
      {resetDemo.isError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          Demo reset failed: {resetDemo.error.message}
        </div>
      )}
      {resetDemo.isSuccess && (
        <div role="status" className="rounded-lg border border-teal-200 bg-teal-50 p-3 text-sm text-teal-900">
          Synthetic records reset: {resetDemo.data.beds} beds and {resetDemo.data.wards} wards.
        </div>
      )}

      {scenariosQuery.isLoading ? (
        <p role="status" className="text-sm text-slate-500">Loading scenario catalog...</p>
      ) : (
        modules.map((module) => (
          <section key={module} aria-label={module} className="space-y-3">
            <h2 className="text-lg font-semibold text-slate-900">{module}</h2>
            <div className="grid gap-4 xl:grid-cols-2">
              {scenariosQuery.data?.scenarios
                .filter((scenario) => scenario.module === module)
                .map((scenario) => {
                  const roleCanRun = Boolean(user && scenario.roles.includes(user.role));
                  const disabled = !roleCanRun || hasExecution || runScenario.isPending;
                  const latest = scenario.last_execution;
                  return (
                    <Card key={scenario.key}>
                      <CardHeader>
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <CardTitle>{scenario.title}</CardTitle>
                          <Badge variant={scenario.kind === "success" ? "emerald" : "amber"}>
                            {scenario.kind === "success" ? "Successful path" : "Exception path"}
                          </Badge>
                        </div>
                        <CardDescription>{scenario.starting_conditions}</CardDescription>
                      </CardHeader>
                      <CardContent className="space-y-3">
                        <p className="text-sm text-slate-700">{scenario.expected_result}</p>
                        <p className="text-xs text-slate-500">
                          Authorized roles: {scenario.roles.map(getRoleLabel).join(", ")}
                        </p>
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={disabled}
                          title={
                            !roleCanRun
                              ? "Sign in with an authorized role to run this scenario."
                              : hasExecution
                                ? "Reset synthetic demo data before running another scenario."
                                : undefined
                          }
                          onClick={() => runScenario.mutate(scenario.key)}
                        >
                          <FlaskConical className="h-4 w-4" />
                          Run scenario
                        </Button>
                        {!roleCanRun && (
                          <p className="text-xs text-slate-500">
                            This role can view the scenario but cannot run its operational actions.
                          </p>
                        )}
                        {latest && (
                          <div
                            className={`rounded-lg border p-3 ${
                              latest.outcome === "PASSED"
                                ? "border-teal-200 bg-teal-50"
                                : "border-rose-200 bg-rose-50"
                            }`}
                          >
                            <div className="flex items-center gap-2 text-sm font-medium">
                              {latest.outcome === "PASSED" ? (
                                <CheckCircle2 className="h-4 w-4 text-teal-700" />
                              ) : (
                                <XCircle className="h-4 w-4 text-rose-700" />
                              )}
                              {latest.outcome === "PASSED" ? "Scenario passed" : "Scenario failed"}
                              <span className="text-xs font-normal text-slate-600">
                                by {getRoleLabel(latest.actor_role)}
                              </span>
                            </div>
                            <p className="mt-1 text-xs text-slate-700">
                              {latest.expected_result}
                            </p>
                            <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap break-words rounded bg-white/70 p-2 text-[11px] text-slate-700">
                              {JSON.stringify(latest.actual_result, null, 2)}
                            </pre>
                            <div className="mt-2 flex flex-wrap gap-3 text-xs">
                              <Link className="text-teal-800 underline" to="/agents">Workflow history</Link>
                              <Link className="text-teal-800 underline" to="/alerts">Alerts</Link>
                              <Link className="text-teal-800 underline" to="/audit-logs">Audit history</Link>
                            </div>
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  );
                })}
            </div>
          </section>
        ))
      )}

      {runScenario.data && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-slate-200 bg-white p-3 text-sm text-slate-700"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          Scenario result saved to the database. Refresh the page to view the persisted execution record.
        </div>
      )}
    </div>
  );
}
