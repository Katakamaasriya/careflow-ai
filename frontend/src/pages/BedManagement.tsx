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
  useCreateTurnoverMutation,
  useBedsQuery,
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
  const createTurnover = useCreateTurnoverMutation();
  const confirmVacancy = useConfirmVacancyMutation();
  const wardsQuery = useWardsQuery();
  const [searchTerm, setSearchTerm] = useState("");
  const [wardFilter, setWardFilter] = useState<string>("");
  const [wardTypeFilter, setWardTypeFilter] = useState<string>("");
  const [occupancyFilter, setOccupancyFilter] = useState<string>("");
  const [restrictionFilter, setRestrictionFilter] = useState<string>("");
  const [readinessFilter, setReadinessFilter] = useState<string>("");
  const [selectedBed, setSelectedBed] = useState<Bed | null>(null);
  const [actionMessage, setActionMessage] = useState("");
  const canStartTurnover = user
    ? hasPermission(user.role, "CREATE_WORK_ORDER")
    : false;
  const canConfirmVacancy = user
    ? hasPermission(user.role, "CHANGE_BED_OCCUPANCY")
    : false;

  const { data: beds, isLoading, isError } = useBedsQuery({
    search: searchTerm || undefined,
    ward_code: wardFilter || undefined,
    ward_type: (wardTypeFilter as WardType) || undefined,
    occupancy_state: (occupancyFilter as OccupancyState) || undefined,
    restriction_status: (restrictionFilter as RestrictionStatus) || undefined,
    readiness_status: (readinessFilter as ReadinessStatus) || undefined,
  });

  const uniqueWards = Array.from(new Set(beds?.map((b) => b.ward_code) || []));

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
            The synthetic bed inventory could not be retrieved.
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
            Track synthetic bed occupancy, vacancy confirmation, restrictions, cleaning, inspection, and readiness.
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
      {createTurnover.isError && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {createTurnover.error instanceof Error
            ? createTurnover.error.message
            : "Could not start bed cleaning. Try again or contact an administrator."}
        </p>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Filters</CardTitle>
          <CardDescription>Filter beds by ward, occupancy, restriction, or readiness status</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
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
              {uniqueWards.map((ward) => (
                <option key={ward} value={ward}>
                  {ward}
                </option>
              ))}
            </select>
            <select
              value={wardTypeFilter}
              onChange={(e) => setWardTypeFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Ward Types</option>
              <option value="GENERAL">General Ward</option>
              <option value="SPECIAL">Special Ward</option>
              <option value="ICU">ICU</option>
              <option value="SEMI_PRIVATE">Semi-Private Ward</option>
            </select>
            <select
              value={occupancyFilter}
              onChange={(e) => setOccupancyFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Occupancy</option>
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
              <CardDescription>Synthetic demonstration data across 4 wards</CardDescription>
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
              {selectedBed.vacancy_confirmed &&
                selectedBed.restriction_status === "NONE" &&
                !selectedBed.active_case_id && (
                  <div className="border-t border-slate-200 pt-4">
                    {canStartTurnover ? (
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={createTurnover.isPending}
                        onClick={() => {
                          const now = new Date().toISOString();
                          createTurnover.mutate(
                            {
                              event_id: `evt-${crypto.randomUUID()}`,
                              source: "mock_bed_mgmt",
                              event_type: "PATIENT_DISCHARGE_CONFIRMED",
                              entity_id: selectedBed.bed_code,
                              occurred_at: now,
                              schema_version: "1.0",
                              correlation_id: crypto.randomUUID(),
                              payload: {
                                discharge_confirmed: true,
                                physical_vacancy_confirmed: true,
                                cleaning_category: "STANDARD_TERMINAL",
                              },
                            },
                            {
                              onSuccess: (result) => {
                                setActionMessage(
                                  result.work_order_id
                                    ? `Cleaning work order created for ${selectedBed.bed_code}.`
                                    : result.exception_reason ??
                                        "Staff review is needed before cleaning can start."
                                );
                                setSelectedBed(null);
                              },
                            }
                          );
                        }}
                      >
                        {createTurnover.isPending ? "Starting cleaning..." : "Start cleaning"}
                      </Button>
                    ) : (
                      <DisabledButton
                        requiredPermission={getPermissionLabel("CREATE_WORK_ORDER")}
                        requiredRole={getRoleLabel("BED_COORDINATOR")}
                        size="sm"
                        variant="primary"
                      >
                        Start cleaning
                      </DisabledButton>
                    )}
                  </div>
                )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
