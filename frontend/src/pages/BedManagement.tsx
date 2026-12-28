import { useState } from "react";
import {
  BedDouble,
  Search,
  CheckCircle2,
  XCircle,
  AlertTriangle,
} from "lucide-react";
import {
  useConfirmVacancyMutation,
  useUpdateBedOccupancyMutation,
  useUpdateBedRestrictionMutation,
  useBedsQuery,
  useWardTypesQuery,
  useWardsQuery,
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
import type { Bed, OccupancyState, RestrictionStatus, CleaningStatus, InspectionStatus, ReadinessStatus, WardType } from "@/types/beds";
import { getPermissionLabel, getRoleLabel, hasPermission } from "@/lib/permissions";

const OCCUPANCY_VARIANT_MAP: Record<OccupancyState, "neutral" | "teal" | "emerald" | "amber"> = {
  OCCUPIED: "neutral",
  VACANT: "teal",
  RESERVED: "amber",
};

const RESTRICTION_VARIANT_MAP: Record<RestrictionStatus, "neutral" | "rose" | "amber"> = {
  NONE: "neutral",
  ISOLATION: "rose",
  MAINTENANCE: "amber",
  CLINICAL_HOLD: "rose",
};

const CLEANING_VARIANT_MAP: Record<CleaningStatus, "neutral" | "amber" | "teal" | "emerald"> = {
  NOT_STARTED: "neutral",
  PENDING: "amber",
  IN_PROGRESS: "teal",
  COMPLETED: "emerald",
};

const INSPECTION_VARIANT_MAP: Record<InspectionStatus, "neutral" | "amber" | "emerald" | "rose"> = {
  NOT_STARTED: "neutral",
  PENDING: "amber",
  APPROVED: "emerald",
  REJECTED: "rose",
};

const READINESS_VARIANT_MAP: Record<ReadinessStatus, "neutral" | "rose" | "emerald"> = {
  NOT_READY: "neutral",
  BLOCKED: "rose",
  READY: "emerald",
};

export function BedManagement() {
  const { user } = useAuth();
  const confirmVacancy = useConfirmVacancyMutation();
  const updateRestriction = useUpdateBedRestrictionMutation();
  const updateOccupancy = useUpdateBedOccupancyMutation();
  const wardsQuery = useWardsQuery();
  const wardTypesQuery = useWardTypesQuery();
  const [searchTerm, setSearchTerm] = useState("");
  const [wardFilter, setWardFilter] = useState<string>("");
  const [wardTypeFilter, setWardTypeFilter] = useState<string>("");
  const [occupancyFilter, setOccupancyFilter] = useState<string>("");
  const [restrictionFilter, setRestrictionFilter] = useState<string>("");
  const [cleaningFilter, setCleaningFilter] = useState<string>("");
  const [inspectionFilter, setInspectionFilter] = useState<string>("");
  const [readinessFilter, setReadinessFilter] = useState<string>("");
  const [selectedBed, setSelectedBed] = useState<Bed | null>(null);
  const [actionMessage, setActionMessage] = useState("");
  const canConfirmVacancy = user
    ? hasPermission(user.role, "CHANGE_BED_OCCUPANCY")
    : false;
  const canManageBedStatus = user
    ? hasPermission(user.role, "MANAGE_RESTRICTIONS") ||
      hasPermission(user.role, "CHANGE_BED_OCCUPANCY")
    : false;

  const { data: beds, isLoading, isError } = useBedsQuery({
    search: searchTerm || undefined,
    ward_id: wardFilter || undefined,
    ward_type: (wardTypeFilter as WardType) || undefined,
    occupancy_state: (occupancyFilter as OccupancyState) || undefined,
    restriction_status: (restrictionFilter as RestrictionStatus) || undefined,
    cleaning_status: (cleaningFilter as CleaningStatus) || undefined,
    inspection_status: (inspectionFilter as InspectionStatus) || undefined,
    readiness_status: (readinessFilter as ReadinessStatus) || undefined,
  });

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

  if (isError || !beds) {
    return (
      <Card className="border-rose-200 bg-rose-50/40">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-rose-800">
            <AlertTriangle className="h-4 w-4" />
            Unable to Load Bed Data
          </CardTitle>
          <CardDescription className="text-rose-700">
            The bed inventory could not be retrieved.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Bed Management</h1>
          <p className="mt-1 text-sm text-slate-600">
            Track bed occupancy, vacancy confirmation, restrictions, cleaning, inspection, and readiness.
          </p>
        </div>
      </div>

      {wardsQuery.data && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
          {wardsQuery.data.map((ward) => (
            <Card key={ward.id}>
              <CardContent className="p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{ward.name}</p>
                    <p className="text-xs text-slate-500">{ward.code} · Floor {ward.floor}</p>
                  </div>
                  <Badge variant="navy">{ward.ward_type.replace("_", "-")}</Badge>
                </div>
                <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
                  <div><p className="font-semibold">{ward.total_beds}</p><p className="text-slate-500">Beds</p></div>
                  <div><p className="font-semibold">{ward.occupied_beds}</p><p className="text-slate-500">Occupied</p></div>
                  <div><p className="font-semibold text-emerald-700">{ward.ready_beds}</p><p className="text-slate-500">Ready</p></div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {actionMessage && (
        <p role="status" className="rounded-lg border border-teal-200 bg-teal-50 p-3 text-sm text-teal-900">
          {actionMessage}
        </p>
      )}
      {confirmVacancy.isError && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {confirmVacancy.error instanceof Error
            ? confirmVacancy.error.message
            : "Could not confirm physical vacancy. Try again or contact an administrator."}
        </p>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Filters</CardTitle>
          <CardDescription>Filter beds by ward classification, occupancy, restrictions, cleaning, inspection, or readiness.</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-8 gap-3">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
              <input
                type="text"
                placeholder="Search beds..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
              />
            </div>
            <select
              value={wardFilter}
              onChange={(e) => setWardFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Wards</option>
              {(wardsQuery.data ?? []).filter((ward) => ward.active).map((ward) => (
                <option key={ward.id} value={ward.id}>
                  {ward.name} ({ward.code})
                </option>
              ))}
            </select>
            <select
              value={wardTypeFilter}
              onChange={(e) => setWardTypeFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Ward Types</option>
              {(wardTypesQuery.data ?? []).filter((wardType) => wardType.active).map((wardType) => (
                <option key={wardType.id} value={wardType.code}>{wardType.name}</option>
              ))}
            </select>
            <select
              value={occupancyFilter}
              onChange={(e) => setOccupancyFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Bed Status</option>
              <option value="OCCUPIED">Occupied</option>
              <option value="VACANT">Vacant</option>
              <option value="RESERVED">Reserved</option>
            </select>
            <select
              value={restrictionFilter}
              onChange={(e) => setRestrictionFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Restrictions</option>
              <option value="NONE">None</option>
              <option value="ISOLATION">Isolation</option>
              <option value="MAINTENANCE">Maintenance</option>
              <option value="CLINICAL_HOLD">Clinical Hold</option>
            </select>
            <select
              value={cleaningFilter}
              onChange={(e) => setCleaningFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Cleaning</option>
              <option value="NOT_STARTED">Not Started</option>
              <option value="PENDING">Pending</option>
              <option value="IN_PROGRESS">In Progress</option>
              <option value="COMPLETED">Completed</option>
            </select>
            <select
              value={inspectionFilter}
              onChange={(e) => setInspectionFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Inspection</option>
              <option value="NOT_STARTED">Not Started</option>
              <option value="PENDING">Pending</option>
              <option value="APPROVED">Approved</option>
              <option value="REJECTED">Rejected</option>
            </select>
            <select
              value={readinessFilter}
              onChange={(e) => setReadinessFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Readiness</option>
              <option value="NOT_READY">Not Ready</option>
              <option value="BLOCKED">Blocked</option>
              <option value="READY">Ready</option>
            </select>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Bed Inventory ({beds.length} beds)</CardTitle>
              <CardDescription>Bed status across all wards</CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs font-medium text-slate-500 uppercase tracking-wider">
                  <th className="px-4 py-3">Bed Code</th>
                  <th className="px-4 py-3">Ward</th>
                  <th className="px-4 py-3">Room</th>
                  <th className="px-4 py-3">Occupancy</th>
                  <th className="px-4 py-3">Vacancy Confirmed</th>
                  <th className="px-4 py-3">Restriction</th>
                  <th className="px-4 py-3">Cleaning</th>
                  <th className="px-4 py-3">Inspection</th>
                  <th className="px-4 py-3">Readiness</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {beds.map((bed) => (
                  <tr key={bed.id} className="hover:bg-slate-50 transition-colors">
                    <td className="px-4 py-3 font-medium text-slate-900">{bed.bed_code}</td>
                    <td className="px-4 py-3 text-slate-600">{bed.ward_code}</td>
                    <td className="px-4 py-3 text-slate-600">{bed.room_number}</td>
                    <td className="px-4 py-3">
                      <Badge variant={OCCUPANCY_VARIANT_MAP[bed.occupancy_state]}>
                        {bed.occupancy_state.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      {bed.vacancy_confirmed ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      ) : (
                        <XCircle className="h-4 w-4 text-slate-400" />
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={RESTRICTION_VARIANT_MAP[bed.restriction_status]}>
                        {bed.restriction_status.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={CLEANING_VARIANT_MAP[bed.cleaning_status]}>
                        {bed.cleaning_status.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={INSPECTION_VARIANT_MAP[bed.inspection_status]}>
                        {bed.inspection_status.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={READINESS_VARIANT_MAP[bed.readiness_status]}>
                        {bed.readiness_status.replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setSelectedBed(bed)}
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

      {selectedBed && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <Card className="max-w-2xl w-full max-h-[90vh] overflow-y-auto">
            <CardHeader>
              <div className="flex items-start justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <BedDouble className="h-5 w-5 text-teal-600" />
                    {selectedBed.bed_code}
                  </CardTitle>
                  <CardDescription>
                    {selectedBed.ward_name} · Room {selectedBed.room_number}
                  </CardDescription>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setSelectedBed(null)}
                  className="text-slate-400 hover:text-slate-900"
                >
                  <XCircle className="h-4 w-4" />
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Occupancy State</p>
                  <Badge variant={OCCUPANCY_VARIANT_MAP[selectedBed.occupancy_state]}>
                    {selectedBed.occupancy_state.replace("_", " ")}
                  </Badge>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Vacancy Confirmed</p>
                  {selectedBed.vacancy_confirmed ? (
                    <div className="flex items-center gap-1 text-emerald-700 text-sm">
                      <CheckCircle2 className="h-4 w-4" />
                      {selectedBed.vacancy_confirmed_at
                        ? new Date(selectedBed.vacancy_confirmed_at).toLocaleString()
                        : "Confirmed"}
                    </div>
                  ) : (
                    <div className="flex items-center gap-1 text-slate-500 text-sm">
                      <XCircle className="h-4 w-4" />
                      Not Confirmed
                    </div>
                  )}
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Restriction Status</p>
                  <Badge variant={RESTRICTION_VARIANT_MAP[selectedBed.restriction_status]}>
                    {selectedBed.restriction_status.replace("_", " ")}
                  </Badge>
                  {selectedBed.restriction_reason && (
                    <p className="text-xs text-slate-600 mt-1">{selectedBed.restriction_reason}</p>
                  )}
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Cleaning Status</p>
                  <Badge variant={CLEANING_VARIANT_MAP[selectedBed.cleaning_status]}>
                    {selectedBed.cleaning_status.replace("_", " ")}
                  </Badge>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Inspection Status</p>
                  <Badge variant={INSPECTION_VARIANT_MAP[selectedBed.inspection_status]}>
                    {selectedBed.inspection_status.replace("_", " ")}
                  </Badge>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Readiness Status</p>
                  <Badge variant={READINESS_VARIANT_MAP[selectedBed.readiness_status]}>
                    {selectedBed.readiness_status.replace("_", " ")}
                  </Badge>
                  {selectedBed.last_verified_at && (
                    <p className="text-xs text-slate-600 mt-1">
                      Verified: {new Date(selectedBed.last_verified_at).toLocaleString()}
                    </p>
                  )}
                </div>
              </div>

              {selectedBed.occupancy_state === "OCCUPIED" && !selectedBed.vacancy_confirmed && (
                <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3">
                  <p className="text-sm font-medium text-amber-900">Confirm this bed is physically vacant</p>
                  <p className="text-xs text-amber-800 mt-1 mb-3">
                    Do this only after the bed has been checked and is free from an active restriction.
                  </p>
                  {canConfirmVacancy ? (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={confirmVacancy.isPending}
                      onClick={() => {
                        confirmVacancy.mutate(selectedBed.id, {
                          onSuccess: (bed) => {
                            setSelectedBed(bed);
                            setActionMessage(`Physical vacancy confirmed for ${bed.bed_code}.`);
                          },
                        });
                      }}
                    >
                      {confirmVacancy.isPending ? "Confirming..." : "Confirm physical vacancy"}
                    </Button>
                  ) : (
                    <DisabledButton
                      requiredPermission={getPermissionLabel("CHANGE_BED_OCCUPANCY")}
                      requiredRole={getRoleLabel("BED_COORDINATOR")}
                      size="sm"
                      variant="primary"
                    >
                      Confirm physical vacancy
                    </DisabledButton>
                  )}
                </div>
              )}

              {selectedBed.active_case_id && (
                <div className="rounded-lg border border-teal-200 bg-teal-50/60 p-3">
                  <p className="text-xs font-medium text-teal-800 mb-1">Active Workflow Case</p>
                  <p className="text-sm text-teal-900">Case ID: {selectedBed.active_case_id}</p>
                </div>
              )}

              {canManageBedStatus && (
                <div className="rounded-lg border border-slate-200 p-3 space-y-3">
                  <p className="text-sm font-medium text-slate-800">Authorized bed status correction</p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <label className="text-xs text-slate-600">
                      Occupancy
                      <select
                        className="mt-1 w-full rounded-md border border-slate-300 p-2 text-sm"
                        value={selectedBed.occupancy_state}
                        disabled={updateOccupancy.isPending || Boolean(selectedBed.active_case_id)}
                        onChange={(event) => {
                          const occupancyState = event.target.value as OccupancyState;
                          updateOccupancy.mutate(
                            {
                              bedId: selectedBed.id,
                              occupancyState,
                              vacancyConfirmed:
                                occupancyState === "VACANT",
                            },
                            {
                              onSuccess: (bed) => {
                                setSelectedBed(bed);
                                setActionMessage(`Occupancy updated for ${bed.bed_code}.`);
                              },
                            }
                          );
                        }}
                      >
                        <option value="OCCUPIED">Occupied</option>
                        <option value="VACANT">Vacant - vacancy confirmed</option>
                        <option value="RESERVED">Reserved</option>
                      </select>
                    </label>
                    <label className="text-xs text-slate-600">
                      Restriction
                      <select
                        className="mt-1 w-full rounded-md border border-slate-300 p-2 text-sm"
                        value={selectedBed.restriction_status}
                        disabled={updateRestriction.isPending}
                        onChange={(event) => {
                          const restrictionStatus = event.target.value as RestrictionStatus;
                          updateRestriction.mutate(
                            {
                              bedId: selectedBed.id,
                              restrictionStatus,
                              restrictionReason:
                                restrictionStatus === "NONE"
                                  ? undefined
                                  : "Authorized operational restriction",
                            },
                            {
                              onSuccess: (bed) => {
                                setSelectedBed(bed);
                                setActionMessage(`Restriction updated for ${bed.bed_code}.`);
                              },
                            }
                          );
                        }}
                      >
                        <option value="NONE">No restriction</option>
                        <option value="ISOLATION">Isolation</option>
                        <option value="MAINTENANCE">Maintenance</option>
                        <option value="CLINICAL_HOLD">Clinical hold</option>
                      </select>
                    </label>
                  </div>
                  {selectedBed.active_case_id && (
                    <p className="text-xs text-amber-700">
                      Occupancy changes are disabled while a turnover case is active.
                    </p>
                  )}
                </div>
              )}
              {!canManageBedStatus && (
                <DisabledButton
                  requiredPermission={getPermissionLabel("CHANGE_BED_OCCUPANCY")}
                  requiredRole="Bed Coordinator or Operations Admin"
                  size="sm"
                  variant="secondary"
                >
                  Authorized bed status correction
                </DisabledButton>
              )}

              <div className="grid grid-cols-2 gap-4 text-xs text-slate-500">
                <div>
                  <p className="font-medium">Created</p>
                  <p>{new Date(selectedBed.created_at).toLocaleString()}</p>
                </div>
                <div>
                  <p className="font-medium">Last Updated</p>
                  <p>{new Date(selectedBed.updated_at).toLocaleString()}</p>
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 p-3">
                <p className="text-xs font-medium text-slate-700 mb-3">Bed turnover stages</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                  {[
                    ["1. Physical vacancy", "Bed Coordinator", selectedBed.vacancy_confirmed],
                    ["2. Cleaning completed", "Housekeeping Supervisor", selectedBed.cleaning_status === "COMPLETED"],
                    ["3. Inspection", "Inspector", selectedBed.inspection_status === "APPROVED"],
                    ["4. Final readiness", "Inspector with safety verification", selectedBed.readiness_status === "READY"],
                  ].map(([stage, role, complete]) => (
                    <div key={String(stage)} className="rounded-md bg-slate-50 p-2">
                      <p className="font-medium text-slate-800">{stage}</p>
                      <p className="mt-1 text-slate-500">{role}</p>
                      <Badge variant={complete ? "emerald" : "neutral"} className="mt-1">
                        {complete ? "Complete" : "Waiting"}
                      </Badge>
                    </div>
                  ))}
                </div>
                <p className="mt-2 text-xs text-slate-500">
                  Inspection approval must also pass the final safety and mock read-back check before READY.
                </p>
              </div>
              {selectedBed.vacancy_confirmed &&
                selectedBed.restriction_status === "NONE" &&
                !selectedBed.active_case_id && (
                  <div className="rounded-lg border border-teal-200 bg-teal-50/60 p-3">
                    <p className="text-sm font-medium text-teal-900">
                      Next step: Housekeeping Supervisor creates and assigns the cleaning work order.
                    </p>
                  </div>
                )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
