import { useState } from "react";
import { AlertTriangle, CheckCircle2, ClipboardCheck } from "lucide-react";
import {
  useApproveReadinessMutation,
  useInspectionsQuery,
  useSubmitInspectionMutation,
  useWorkflowCasesQuery,
  useWorkOrdersQuery,
} from "@/api/queries";
import { useAuth } from "@/context/AuthContext";
import { DisabledButton } from "@/components/ui/DisabledButton";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { getPermissionLabel, getRoleLabel, hasPermission } from "@/lib/permissions";

export function InspectionApprovals() {
  const { user } = useAuth();
  const workOrders = useWorkOrdersQuery();
  const inspections = useInspectionsQuery();
  const cases = useWorkflowCasesQuery();
  const submitInspection = useSubmitInspectionMutation();
  const approveReadiness = useApproveReadinessMutation();
  const [checklists, setChecklists] = useState<
    Record<string, { passed: boolean; notes: string }>
  >({});

  if (!user) return null;

  const canInspect = hasPermission(user.role, "PERFORM_INSPECTION");
  const canApprove = hasPermission(user.role, "APPROVE_INSPECTION");
  const isLoading = workOrders.isLoading || inspections.isLoading || cases.isLoading;
  const hasError = workOrders.isError || inspections.isError || cases.isError;

  if (isLoading) {
    return <p role="status" className="text-sm text-slate-600">Loading completed cleaning jobs...</p>;
  }

  if (hasError || !workOrders.data || !inspections.data || !cases.data) {
    return (
      <Card className="border-rose-200 bg-rose-50/40">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-rose-800">
            <AlertTriangle className="h-4 w-4" />
            Could not load inspection work
          </CardTitle>
          <CardDescription className="text-rose-700">
            Check the backend connection and try again.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const completedOrders = workOrders.data.filter(
    (order) => order.status === "COMPLETED" || order.status === "REWORK_REQUIRED"
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Inspection & Bed Approval</h1>
        <p className="mt-1 text-sm text-slate-600">
          Check completed cleaning, record evidence, then approve the bed system’s ready status.
        </p>
      </div>

      {(submitInspection.isError || approveReadiness.isError) && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {submitInspection.error instanceof Error
            ? submitInspection.error.message
            : approveReadiness.error instanceof Error
              ? approveReadiness.error.message
              : "The inspection action could not be completed."}
        </p>
      )}
      {submitInspection.isSuccess && (
        <p role="status" className="rounded-lg border border-teal-200 bg-teal-50 p-3 text-sm text-teal-900">
          Inspection saved. A separate approval is still required before the bed can be marked ready.
        </p>
      )}
      {approveReadiness.isSuccess && (
        <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
          Bed system confirmed ready. The workflow is verified.
        </p>
      )}

      {completedOrders.length === 0 ? (
        <Card>
          <CardContent className="p-8 text-center text-sm text-slate-600">
            No completed cleaning jobs are waiting for inspection.
          </CardContent>
        </Card>
      ) : (
        completedOrders.map((order) => {
          const orderInspections = inspections.data
            .filter((item) => item.work_order_id === order.id)
            .sort(
              (a, b) =>
                new Date(b.inspected_at).getTime() -
                new Date(a.inspected_at).getTime()
            );
          const completedAtMs = order.completed_at
            ? new Date(order.completed_at).getTime()
            : null;
          const inspection =
            order.status === "REWORK_REQUIRED"
              ? orderInspections[0]
              : orderInspections.find(
                  (item) =>
                    completedAtMs === null ||
                    new Date(item.inspected_at).getTime() >= completedAtMs
                );
          const previousFailedInspection =
            order.status === "COMPLETED" && !inspection
              ? orderInspections.find((item) => !item.checklist_passed)
              : undefined;
          const workflowCase = cases.data.find((item) => item.id === order.case_id);
          const checklist = checklists[order.id] ?? { passed: false, notes: "" };

          return (
            <Card key={order.id}>
              <CardHeader>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <CardTitle className="flex items-center gap-2">
                      <ClipboardCheck className="h-5 w-5 text-teal-700" />
                      {order.bed_code}
                    </CardTitle>
                    <CardDescription>
                      Cleaning job {order.work_order_code} · {order.ward_code}
                    </CardDescription>
                  </div>
                  <Badge variant={workflowCase?.current_state === "VERIFIED" ? "emerald" : "amber"}>
                    {workflowCase?.current_state === "VERIFIED"
                      ? "Ready and checked"
                      : workflowCase?.current_state?.replace(/_/g, " ") ?? "Waiting for inspection"}
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {inspection ? (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-2">
                    <div className="flex items-center gap-2 text-sm font-medium text-slate-900">
                      {inspection.checklist_passed ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      ) : (
                        <AlertTriangle className="h-4 w-4 text-rose-600" />
                      )}
                      {inspection.checklist_passed ? "Inspection passed" : "Inspection failed"}
                    </div>
                    <p className="text-sm text-slate-700">{inspection.evidence_notes}</p>
                    <p className="text-xs text-slate-500">
                      Recorded by {inspection.inspector_id} ·{" "}
                      {new Date(inspection.inspected_at).toLocaleString()}
                    </p>
                    {order.status === "REWORK_REQUIRED" && (
                      <p className="text-xs text-amber-800">
                        Corrective cleaning must be completed before recording a new inspection.
                      </p>
                    )}
                  </div>
                ) : (
                  <div className="space-y-3">
                    {previousFailedInspection && (
                      <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                        Previous inspection failed ({new Date(previousFailedInspection.inspected_at).toLocaleString()}):{" "}
                        {previousFailedInspection.evidence_notes}
                      </div>
                    )}
                    <label className="block text-sm font-medium text-slate-700">
                      Inspection notes
                      <textarea
                        value={checklist.notes}
                        onChange={(event) =>
                          setChecklists((current) => ({
                            ...current,
                            [order.id]: { ...checklist, notes: event.target.value },
                          }))
                        }
                        rows={3}
                        maxLength={2000}
                        placeholder="Describe the checklist result without patient details."
                        className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                      />
                    </label>
                    <p className="text-xs text-amber-800">
                      Do not enter patient identifiers or clinical details.
                    </p>
                    <label className="flex items-center gap-2 text-sm text-slate-700">
                      <input
                        type="checkbox"
                        checked={checklist.passed}
                        onChange={(event) =>
                          setChecklists((current) => ({
                            ...current,
                            [order.id]: { ...checklist, passed: event.target.checked },
                          }))
                        }
                      />
                      The bed passed the inspection checklist
                    </label>
                    {canInspect ? (
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={
                          submitInspection.isPending ||
                          checklist.notes.trim().length < 3
                        }
                        onClick={() =>
                          submitInspection.mutate({
                            work_order_id: order.id,
                            checklist_passed: checklist.passed,
                            evidence_notes: checklist.notes.trim(),
                          })
                        }
                      >
                        Save inspection
                      </Button>
                    ) : (
                      <DisabledButton
                        requiredPermission={getPermissionLabel("PERFORM_INSPECTION")}
                        requiredRole={getRoleLabel("INSPECTOR")}
                        size="sm"
                        variant="primary"
                      >
                        Save inspection
                      </DisabledButton>
                    )}
                  </div>
                )}

                {inspection?.checklist_passed &&
                  workflowCase?.current_state !== "VERIFIED" &&
                  workflowCase?.current_state === "AWAITING_APPROVAL" &&
                  (canApprove ? (
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={approveReadiness.isPending}
                      onClick={() => approveReadiness.mutate(order.case_id)}
                    >
                      {approveReadiness.isPending ? "Checking bed status..." : "Approve and verify ready"}
                    </Button>
                  ) : (
                    <DisabledButton
                      requiredPermission={getPermissionLabel("APPROVE_INSPECTION")}
                      requiredRole={getRoleLabel("INSPECTOR")}
                      size="sm"
                      variant="secondary"
                    >
                      Approve and verify ready
                    </DisabledButton>
                  ))}
              </CardContent>
            </Card>
          );
        })
      )}
    </div>
  );
}
