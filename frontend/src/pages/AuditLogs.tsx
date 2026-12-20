import { useState } from "react";
import { Search } from "lucide-react";
import { useAuditLogsQuery } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function AuditLogs() {
  const [search, setSearch] = useState("");
  const { data, isLoading, isError } = useAuditLogsQuery(search);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Audit & Activity Logs</h1>
        <p className="mt-1 text-sm text-slate-600">Synthetic operational history for staff actions and safety decisions.</p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Search Audit History</CardTitle>
          <CardDescription>Search by actor, action, case, or correlation ID</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="relative max-w-md">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search audit entries..." className="w-full rounded-lg border border-slate-200 py-2 pl-9 pr-3 text-sm" />
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Recorded Actions ({data?.length ?? 0})</CardTitle></CardHeader>
        <CardContent>
          {isLoading ? <p className="text-sm text-slate-500">Loading audit history...</p> : isError ? <p role="alert" className="text-sm text-rose-700">Unable to load audit history.</p> : !data?.length ? (
            <p className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">No matching audit entries.</p>
          ) : (
            <div className="space-y-3">
              {data.map((row) => (
                <div key={row.id} className="rounded-lg border border-slate-200 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-slate-900">{row.action.replace(/_/g, " ")}</p>
                      <p className="text-xs text-slate-600">{row.actor} · {row.actor_role}</p>
                    </div>
                    <Badge variant="navy">{row.policy_version}</Badge>
                  </div>
                  <div className="mt-2 grid grid-cols-1 gap-2 text-xs text-slate-500 md:grid-cols-3">
                    <p>Correlation: {row.correlation_id}</p>
                    <p>Case: {row.case_id ?? "No workflow case"}</p>
                    <p>{new Date(row.occurred_at).toLocaleString()}</p>
                  </div>
                  {(row.from_state || row.to_state) && <p className="mt-2 text-xs text-slate-700">{row.from_state ?? "Start"} → {row.to_state ?? "Recorded"}</p>}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
