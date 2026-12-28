import { useState } from "react";
import { AlertTriangle, CheckCircle2, RefreshCw } from "lucide-react";
import { useExceptionsQuery, useResolveExceptionMutation } from "@/api/queries";
import { useAuth } from "@/context/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DisabledButton } from "@/components/ui/DisabledButton";
import { getPermissionLabel, hasPermission } from "@/lib/permissions";

export function ExceptionManagement() {
  const [resolutionNotes, setResolutionNotes] = useState<Record<string, string>>({});
  const { user } = useAuth();
  const { data, isLoading, isError, refetch } = useExceptionsQuery();
  const resolve = useResolveExceptionMutation();
  const canResolve = user ? hasPermission(user.role, "RESOLVE_EXCEPTION") : false;

  if (isLoading) return <p className="text-sm text-slate-500">Loading exception queue...</p>;
  if (isError) {
    return (
      <Card>
        <CardHeader><CardTitle>Unable to load exceptions</CardTitle></CardHeader>
        <CardContent><Button onClick={() => refetch()}><RefreshCw className="h-4 w-4" />Retry</Button></CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Exception Management</h1>
        <p className="mt-1 text-sm text-slate-600">Cases requiring staff review. Resolving here does not make a bed ready.</p>
      </div>
      {resolve.isError && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">{resolve.error.message}</p>}
      <Card>
        <CardHeader>
          <CardTitle>Staff Escalation Queue ({data?.length ?? 0})</CardTitle>
          <CardDescription>Safety blocks and failed verification actions</CardDescription>
        </CardHeader>
        <CardContent>
          {!data?.length ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center">
              <CheckCircle2 className="mx-auto h-6 w-6 text-emerald-600" />
              <p className="mt-2 text-sm text-slate-600">No cases require staff escalation.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {data.map((item) => (
                <div key={item.id} className="rounded-lg border border-rose-200 bg-rose-50/40 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <AlertTriangle className="h-4 w-4 text-rose-600" />
                        <p className="text-sm font-semibold text-slate-900">{item.case_number} · {item.bed_code}</p>
                      </div>
                      <Badge variant="rose" className="mt-2">{item.exception_type ?? "STAFF REVIEW"}</Badge>
                      <p className="mt-2 text-sm text-slate-700">{item.exception_reason}</p>
                      <p className="mt-1 text-xs text-slate-500">Correlation: {item.correlation_id}</p>
                    </div>
                    {canResolve ? (
                      <div className="w-full max-w-sm space-y-2">
                        <label className="block text-xs font-medium text-slate-700" htmlFor={`resolution-${item.id}`}>
                          Resolution note
                        </label>
                        <textarea
                          id={`resolution-${item.id}`}
                          className="w-full rounded-md border border-slate-300 bg-white p-2 text-sm"
                          rows={2}
                          maxLength={1000}
                          value={resolutionNotes[item.id] ?? ""}
                          onChange={(event) =>
                            setResolutionNotes((current) => ({
                              ...current,
                              [item.id]: event.target.value,
                            }))
                          }
                        />
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={resolve.isPending || (resolutionNotes[item.id] ?? "").trim().length < 3}
                          onClick={() =>
                            resolve.mutate({
                              caseId: item.id,
                              resolutionNotes: resolutionNotes[item.id] ?? "",
                            })
                          }
                        >
                          Resolve after review
                        </Button>
                      </div>
                    ) : (
                      <DisabledButton requiredPermission={getPermissionLabel("RESOLVE_EXCEPTION")} requiredRole="Inspector or Operations Admin" size="sm" variant="secondary">
                        Resolve after review
                      </DisabledButton>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
