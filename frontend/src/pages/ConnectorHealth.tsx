import { PlugZap } from "lucide-react";
import { useHealthQuery } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function ConnectorHealth() {
  const health = useHealthQuery();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Connector Health</h1>
        <p className="mt-1 text-sm text-slate-600">Operational infrastructure and simulated connector status. No real hospital system is connected.</p>
      </div>
      {health.isError && (
        <div role="alert" className="flex items-center justify-between gap-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          <span>The backend health check failed. Connector cards below show configured mock integrations, not live service checks.</span>
          <Button size="sm" variant="secondary" onClick={() => health.refetch()}>Retry</Button>
        </div>
      )}
      <section aria-label="Infrastructure health">
        <h2 className="mb-3 text-sm font-semibold text-slate-900">Real infrastructure</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Backend API</CardTitle>
              <CardDescription>{health.data?.infrastructure?.api.message ?? "Checking backend API..."}</CardDescription>
            </CardHeader>
            <CardContent>
              <Badge variant={health.isError ? "rose" : "emerald"}>
                {health.isLoading ? "Checking..." : health.isError ? "Unavailable" : "Healthy"}
              </Badge>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">PostgreSQL database</CardTitle>
              <CardDescription>{health.data?.infrastructure?.database.message ?? "Checking database connectivity..."}</CardDescription>
            </CardHeader>
            <CardContent>
              <Badge variant={
                health.data?.infrastructure?.database.status === "connected"
                  ? "emerald"
                  : health.isError
                    ? "rose"
                    : "amber"
              }>
                {health.isLoading
                  ? "Checking..."
                  : health.data?.infrastructure?.database.status === "connected"
                    ? "Connected"
                    : health.data?.infrastructure?.database.status ?? "Unavailable"}
              </Badge>
              {health.data?.infrastructure?.database.engine && (
                <p className="mt-2 text-xs text-slate-500">{health.data.infrastructure.database.engine}</p>
              )}
            </CardContent>
          </Card>
        </div>
      </section>
      <section aria-label="Simulated integrations">
      <h2 className="mb-3 text-sm font-semibold text-slate-900">Simulated hospital integrations</h2>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {[
          ["mock_bed_management", "Mock Bed Management", "Bed vacancy and readiness read-back"],
          ["mock_housekeeping", "Mock Housekeeping", "Cleaning work-order updates"],
          ["mock_inspection", "Mock Inspection", "Inspection evidence records"],
          ["mock_ehr", "Mock EHR", "Discharge and vacancy events"],
        ].map(([key, name, description]) => {
          const connector = health.data?.simulated_connectors[key];
          return (
          <Card key={key}>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base"><PlugZap className="h-4 w-4 text-teal-600" />{name}</CardTitle>
              <CardDescription>{description}</CardDescription>
            </CardHeader>
            <CardContent>
              <Badge variant={connector?.status === "degraded" ? "amber" : "neutral"}>
                {connector?.status === "degraded"
                  ? "Simulated error"
                  : health.isLoading
                    ? "Checking..."
                    : "Mock integration"}
              </Badge>
              {connector?.message && <p className="mt-2 text-xs text-slate-600">{connector.message}</p>}
            </CardContent>
          </Card>
          );
        })}
      </div>
      </section>
    </div>
  );
}
