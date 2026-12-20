import { PlugZap, RefreshCw } from "lucide-react";
import { useConnectorSimulationMutation, useHealthQuery } from "@/api/queries";
import { useAuth } from "@/context/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DisabledButton } from "@/components/ui/DisabledButton";
import { getPermissionLabel, getRoleLabel, hasPermission } from "@/lib/permissions";

export function ConnectorHealth() {
  const { user } = useAuth();
  const health = useHealthQuery();
  const simulation = useConnectorSimulationMutation();
  const canControl = user ? hasPermission(user.role, "CONTROL_AGENT_EXECUTION") : false;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Connector Health</h1>
        <p className="mt-1 text-sm text-slate-600">Local simulated hospital integrations for this demo. No real hospital system is connected.</p>
      </div>
      {simulation.isError && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">{simulation.error.message}</p>}
      {simulation.isSuccess && <p role="status" className="rounded-lg border border-teal-200 bg-teal-50 p-3 text-sm text-teal-900">Mock connector mode changed to {simulation.data.mode.replace("_", " ")}.</p>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {[
          ["Mock Bed Management", "Bed vacancy and readiness read-back"],
          ["Mock Housekeeping", "Cleaning work-order updates"],
          ["Mock Inspection", "Synthetic inspection evidence"],
          ["Mock EHR", "Discharge and vacancy events"],
        ].map(([name, description]) => (
          <Card key={name}>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base"><PlugZap className="h-4 w-4 text-teal-600" />{name}</CardTitle>
              <CardDescription>{description}</CardDescription>
            </CardHeader>
            <CardContent>
              <Badge variant={health.isError ? "rose" : "emerald"}>{health.isError ? "Unavailable" : "Local Mock Running"}</Badge>
            </CardContent>
          </Card>
        ))}
      </div>
      <Card>
        <CardHeader><CardTitle>Bed Connector Test Mode</CardTitle><CardDescription>Faults are deterministic and used only for the demo.</CardDescription></CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {canControl ? (
            <>
              <Button size="sm" variant="secondary" disabled={simulation.isPending} onClick={() => simulation.mutate("healthy")}><RefreshCw className="h-3.5 w-3.5" />Set Healthy</Button>
              <Button size="sm" variant="secondary" disabled={simulation.isPending} onClick={() => simulation.mutate("verification_mismatch")}>Simulate Read-Back Mismatch</Button>
              <Button size="sm" variant="secondary" disabled={simulation.isPending} onClick={() => simulation.mutate("connector_failure")}>Simulate Connector Failure</Button>
            </>
          ) : (
            <DisabledButton requiredPermission={getPermissionLabel("CONTROL_AGENT_EXECUTION")} requiredRole={getRoleLabel("OPERATIONS_ADMIN")} size="sm" variant="secondary">
              Operations Admin Controls
            </DisabledButton>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
