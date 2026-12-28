import { useState } from "react";
import {
  Sparkles,
  Search,
  AlertTriangle,
  XCircle,
  User,
  Calendar,
} from "lucide-react";
import {
  useAssignWorkOrderMutation,
  useBedsQuery,
  useCreateWorkOrderMutation,
  useUpdateWorkOrderMutation,
  useWardsQuery,
  useWorkOrdersQuery,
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
import { hasPermission, getPermissionLabel, getRoleLabel } from "@/lib/permissions";
import type { WorkOrder, WorkOrderStatus, SlaStatus, CleaningCategory } from "@/types/workOrders";

const STATUS_VARIANT_MAP: Record<WorkOrderStatus, "neutral" | "teal" | "emerald" | "amber" | "rose"> = {
  PENDING: "neutral",
  ASSIGNED: "teal",
  IN_PROGRESS: "teal",
  COMPLETED: "emerald",
  REWORK_REQUIRED: "rose",
  DELAYED: "amber",
  CANCELLED: "rose",
};

const SLA_VARIANT_MAP: Record<SlaStatus, "emerald" | "amber" | "rose"> = {
  ON_TRACK: "emerald",
  AT_RISK: "amber",
  BREACHED: "rose",
};

const CATEGORY_LABELS: Record<CleaningCategory, string> = {
  STANDARD_TERMINAL: "Standard Terminal",
  ISOLATION_DEEP_CLEAN: "Isolation Deep Clean",
  STAT_TURNOVER: "STAT Turnover",
};

export function HousekeepingWorkOrders() {
  const { user } = useAuth();
  const createWorkOrder = useCreateWorkOrderMutation();
  const assignWorkOrder = useAssignWorkOrderMutation();
  const updateWorkOrder = useUpdateWorkOrderMutation();
  const bedsQuery = useBedsQuery();
  const wardsQuery = useWardsQuery();
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [slaFilter, setSlaFilter] = useState<string>("");
  const [wardFilter, setWardFilter] = useState<string>("");
  const [selectedWorkOrder, setSelectedWorkOrder] = useState<WorkOrder | null>(null);
  const [selectedBedId, setSelectedBedId] = useState("");
  const [selectedStaffId, setSelectedStaffId] = useState("");
  const [selectedStaffName, setSelectedStaffName] = useState("");

  if (!user) {
    return null;
  }

  const { data: workOrders, isLoading, isError } = useWorkOrdersQuery({
    search: searchTerm || undefined,
    status: (statusFilter as WorkOrderStatus) || undefined,
    sla_status: (slaFilter as SlaStatus) || undefined,
    ward_code: wardFilter || undefined,
  });

  const uniqueWards = wardsQuery.data
    ? wardsQuery.data.map((ward) => ward.code)
    : Array.from(new Set(workOrders?.map((wo) => wo.ward_code) || []));
  const availableBeds = (bedsQuery.data ?? []).filter(
    (bed) =>
      bed.occupancy_state === "VACANT" &&
      bed.vacancy_confirmed &&
      bed.restriction_status === "NONE" &&
      bed.cleaning_status === "NOT_STARTED" &&
      bed.inspection_status === "NOT_STARTED" &&
      bed.readiness_status === "NOT_READY" &&
      !bed.active_case_id
  );

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-64 rounded-lg bg-slate-200 animate-pulse" />
        <div className="grid grid-cols-1 gap-4">
          {Array.from({ length: 5 }).map((_, idx) => (
            <div key={idx} className="h-20 rounded-xl bg-white border border-slate-200 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  if (isError || !workOrders) {
    return (
      <Card className="border-rose-200 bg-rose-50/40">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-rose-800">
            <AlertTriangle className="h-4 w-4" />
            Unable to Load Work Orders
          </CardTitle>
          <CardDescription className="text-rose-700">
            Work order information could not be retrieved.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const canCreateWorkOrder = hasPermission(user.role, "CREATE_WORK_ORDER");
  const canAssignWorkOrder = hasPermission(user.role, "ASSIGN_WORK_ORDER");
  const canUpdateStatus = hasPermission(user.role, "UPDATE_CLEANING_STATUS");

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Housekeeping Work Orders</h1>
          <p className="mt-1 text-sm text-slate-600">
            Coordinate idempotent cleaning work orders, staff assignments, cleaning progress, and SLA compliance.
          </p>
        </div>
      </div>

      {updateWorkOrder.isError && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {updateWorkOrder.error instanceof Error
            ? updateWorkOrder.error.message
            : "Could not update this cleaning work order."}
        </p>
      )}
      {(createWorkOrder.isError || assignWorkOrder.isError) && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {(createWorkOrder.error ?? assignWorkOrder.error) instanceof Error
            ? (createWorkOrder.error ?? assignWorkOrder.error)?.message
            : "Could not save this housekeeping action."}
        </p>
      )}
      {createWorkOrder.isSuccess && (
        <p role="status" className="rounded-lg border border-teal-200 bg-teal-50 p-3 text-sm text-teal-900">
          Cleaning work order created. Assign housekeeping staff before starting.
        </p>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Create a cleaning work order</CardTitle>
          <CardDescription>
            Choose a bed only after the Bed Coordinator has confirmed physical vacancy and restrictions are clear.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 sm:flex-row">
          <select
            aria-label="Vacant bed for cleaning work order"
            value={selectedBedId}
            onChange={(event) => setSelectedBedId(event.target.value)}
            className="min-w-0 flex-1 rounded-lg border border-slate-200 px-3 py-2 text-sm"
          >
            <option value="">Select a confirmed vacant bed</option>
            {availableBeds.map((bed) => (
              <option key={bed.id} value={bed.id}>
                {bed.bed_code} · {bed.ward_code}
              </option>
            ))}
          </select>
          {canCreateWorkOrder ? (
            <Button
              variant="primary"
              size="sm"
              disabled={!selectedBedId || createWorkOrder.isPending || bedsQuery.isLoading}
              onClick={() =>
                createWorkOrder.mutate(
                  {
                    bed_id: selectedBedId,
                    cleaning_category: "STANDARD_TERMINAL",
                    idempotency_key: `hk-${crypto.randomUUID()}`,
                  },
                  { onSuccess: () => setSelectedBedId("") }
                )
              }
            >
              {createWorkOrder.isPending ? "Creating..." : "Create work order"}
            </Button>
          ) : (
            <DisabledButton
              requiredPermission={getPermissionLabel("CREATE_WORK_ORDER")}
              requiredRole="Housekeeping Supervisor or Operations Admin"
              size="sm"
              variant="primary"
            >
              Create work order
            </DisabledButton>
          )}
        </CardContent>
        {bedsQuery.isError && (
          <p role="alert" className="px-6 pb-4 text-sm text-rose-700">
            Could not load beds to create a work order. Check the backend connection.
          </p>
        )}
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Filters</CardTitle>
          <CardDescription>Filter work orders by status, SLA, or ward</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
              <input
                type="text"
                placeholder="Search work orders..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Statuses</option>
              <option value="PENDING">Pending</option>
              <option value="ASSIGNED">Assigned</option>
              <option value="IN_PROGRESS">In Progress</option>
              <option value="COMPLETED">Completed</option>
              <option value="REWORK_REQUIRED">Corrective cleaning required</option>
              <option value="DELAYED">Delayed</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
            <select
              value={slaFilter}
              onChange={(e) => setSlaFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All SLA Status</option>
              <option value="ON_TRACK">On Track</option>
              <option value="AT_RISK">At Risk</option>
              <option value="BREACHED">Breached</option>
            </select>
            <select
              value={wardFilter}
              onChange={(e) => setWardFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Wards</option>
              {uniqueWards.map((ward) => (
                <option key={ward} value={ward}>
                  {ward}
                </option>
              ))}
            </select>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Work Orders ({workOrders.length})</CardTitle>
              <CardDescription>Assignments, progress, and service-level status</CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs font-medium text-slate-500 uppercase tracking-wider">
                  <th className="px-4 py-3">Work Order</th>
                  <th className="px-4 py-3">Case</th>
                  <th className="px-4 py-3">Bed</th>
                  <th className="px-4 py-3">Ward</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">SLA</th>
                  <th className="px-4 py-3">Assigned Staff</th>
                  <th className="px-4 py-3">SLA Due</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {workOrders.map((wo) => (
                  <tr key={wo.id} className="hover:bg-slate-50 transition-colors">
                    <td className="px-4 py-3 font-medium text-slate-900">{wo.work_order_code}</td>
                    <td className="px-4 py-3 text-slate-600">{wo.case_number}</td>
                    <td className="px-4 py-3 text-slate-600">{wo.bed_code}</td>
                    <td className="px-4 py-3 text-slate-600">{wo.ward_code}</td>
                    <td className="px-4 py-3">
                      <Badge variant="neutral">{CATEGORY_LABELS[wo.cleaning_category]}</Badge>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={STATUS_VARIANT_MAP[wo.status]}>
                        {wo.status.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={SLA_VARIANT_MAP[wo.sla_status]}>
                        {wo.sla_status.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      {wo.assigned_staff.length > 0 ? (
                        <div className="flex items-center gap-1">
                          <User className="h-3 w-3 text-slate-400" />
                          <span className="text-slate-600">{wo.assigned_staff[0].staff_name}</span>
                        </div>
                      ) : (
                        <span className="text-slate-400">Unassigned</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {new Date(wo.sla_due_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setSelectedWorkOrder(wo)}
                        className="text-xs"
                      >
                        Details
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {selectedWorkOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <Card className="max-w-2xl w-full max-h-[90vh] overflow-y-auto">
            <CardHeader>
              <div className="flex items-start justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <Sparkles className="h-5 w-5 text-teal-600" />
                    {selectedWorkOrder.work_order_code}
                  </CardTitle>
                  <CardDescription>
                    {selectedWorkOrder.case_number} · {selectedWorkOrder.bed_code}
                  </CardDescription>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setSelectedWorkOrder(null)}
                  className="text-slate-400 hover:text-slate-900"
                >
                  <XCircle className="h-4 w-4" />
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Cleaning Category</p>
                  <Badge variant="neutral">{CATEGORY_LABELS[selectedWorkOrder.cleaning_category]}</Badge>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Status</p>
                  <Badge variant={STATUS_VARIANT_MAP[selectedWorkOrder.status]}>
                    {selectedWorkOrder.status.replace("_", " ")}
                  </Badge>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">SLA Status</p>
                  <Badge variant={SLA_VARIANT_MAP[selectedWorkOrder.sla_status]}>
                    {selectedWorkOrder.sla_status.replace("_", " ")}
                  </Badge>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">SLA Due</p>
                  <div className="flex items-center gap-1 text-slate-700 text-sm">
                    <Calendar className="h-3 w-3" />
                    {new Date(selectedWorkOrder.sla_due_at).toLocaleString()}
                  </div>
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 p-3">
                <p className="text-xs font-medium text-slate-500 mb-2">Assigned Staff</p>
                {selectedWorkOrder.assigned_staff.length > 0 ? (
                  <div className="space-y-2">
                    {selectedWorkOrder.assigned_staff.map((staff) => (
                      <div key={staff.staff_id} className="flex items-center justify-between text-sm">
                        <div className="flex items-center gap-2">
                          <User className="h-4 w-4 text-slate-400" />
                          <span className="text-slate-700">{staff.staff_name}</span>
                        </div>
                        <Badge variant="neutral">{staff.role}</Badge>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">No staff assigned</p>
                )}
                {(selectedWorkOrder.status === "PENDING" ||
                  selectedWorkOrder.status === "ASSIGNED" ||
                  selectedWorkOrder.status === "REWORK_REQUIRED") && (
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <input
                      aria-label="Staff ID"
                      value={selectedStaffId}
                      onChange={(event) => setSelectedStaffId(event.target.value)}
                      placeholder="Staff ID"
                      className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
                    />
                    <input
                      aria-label="Staff name"
                      value={selectedStaffName}
                      onChange={(event) => setSelectedStaffName(event.target.value)}
                      placeholder="Staff name"
                      className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
                    />
                    {canAssignWorkOrder ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={!selectedStaffId.trim() || !selectedStaffName.trim() || assignWorkOrder.isPending}
                        onClick={() => {
                          assignWorkOrder.mutate(
                            {
                              workOrderId: selectedWorkOrder.id,
                              staff_id: selectedStaffId.trim(),
                              staff_name: selectedStaffName.trim(),
                            },
                            {
                              onSuccess: (updated) => {
                                setSelectedWorkOrder(updated);
                                setSelectedStaffId("");
                                setSelectedStaffName("");
                              },
                            }
                          );
                        }}
                      >
                        {assignWorkOrder.isPending ? "Assigning..." : "Assign staff"}
                      </Button>
                    ) : (
                      <DisabledButton
                        requiredPermission={getPermissionLabel("ASSIGN_WORK_ORDER")}
                        requiredRole="Housekeeping Supervisor or Operations Admin"
                        size="sm"
                        variant="secondary"
                      >
                        Assign staff
                      </DisabledButton>
                    )}
                  </div>
                )}
              </div>

              {selectedWorkOrder.status !== "COMPLETED" && selectedWorkOrder.status !== "CANCELLED" && (
                <div className="rounded-lg border border-teal-200 bg-teal-50/60 p-3">
                  <p className="text-xs font-medium text-teal-800 mb-2">Update Status</p>
                  <div className="flex gap-2">
                    {(selectedWorkOrder.status === "PENDING" ||
                      selectedWorkOrder.status === "ASSIGNED" ||
                      selectedWorkOrder.status === "REWORK_REQUIRED") && (
                      canUpdateStatus ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          className="text-xs"
                          disabled={updateWorkOrder.isPending}
                          onClick={() =>
                            updateWorkOrder.mutate(
                              {
                                workOrderId: selectedWorkOrder.id,
                                status: "IN_PROGRESS",
                              },
                              { onSuccess: setSelectedWorkOrder }
                            )
                          }
                        >
                          {updateWorkOrder.isPending ? "Saving..." : "Mark In Progress"}
                        </Button>
                      ) : (
                        <DisabledButton
                          requiredPermission={getPermissionLabel("UPDATE_CLEANING_STATUS")}
                          requiredRole={getRoleLabel("HOUSEKEEPING_SUPERVISOR")}
                          size="sm"
                          variant="secondary"
                          className="text-xs"
                        >
                          Mark In Progress
                        </DisabledButton>
                      )
                    )}
                    {selectedWorkOrder.status === "IN_PROGRESS" && (
                      canUpdateStatus ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          className="text-xs"
                          disabled={updateWorkOrder.isPending}
                          onClick={() =>
                            updateWorkOrder.mutate(
                              {
                                workOrderId: selectedWorkOrder.id,
                                status: "COMPLETED",
                              },
                              { onSuccess: setSelectedWorkOrder }
                            )
                          }
                        >
                          {updateWorkOrder.isPending ? "Saving..." : "Mark Completed"}
                        </Button>
                      ) : (
                        <DisabledButton
                          requiredPermission={getPermissionLabel("UPDATE_CLEANING_STATUS")}
                          requiredRole={getRoleLabel("HOUSEKEEPING_SUPERVISOR")}
                          size="sm"
                          variant="secondary"
                          className="text-xs"
                        >
                          Mark Completed
                        </DisabledButton>
                      )
                    )}
                  </div>
                  <p className="text-[11px] text-teal-700 mt-2">
                    Note: Cleaning completion does not automatically mark bed READY. Inspection and authorization required.
                  </p>
                </div>
              )}

              <div className="grid grid-cols-2 gap-4 text-xs text-slate-500">
                <div>
                  <p className="font-medium">Started</p>
                  <p>{selectedWorkOrder.started_at ? new Date(selectedWorkOrder.started_at).toLocaleString() : "Not started"}</p>
                </div>
                <div>
                  <p className="font-medium">Completed</p>
                  <p>{selectedWorkOrder.completed_at ? new Date(selectedWorkOrder.completed_at).toLocaleString() : "Not completed"}</p>
                </div>
                <div>
                  <p className="font-medium">Created</p>
                  <p>{new Date(selectedWorkOrder.created_at).toLocaleString()}</p>
                </div>
                <div>
                  <p className="font-medium">Last Updated</p>
                  <p>{new Date(selectedWorkOrder.updated_at).toLocaleString()}</p>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
