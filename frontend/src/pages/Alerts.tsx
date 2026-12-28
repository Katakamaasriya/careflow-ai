import { useState } from "react";
import {
  Bell,
  Search,
  AlertTriangle,
  Info,
  ShieldAlert,
  XCircle,
  Clock,
} from "lucide-react";
import {
  useAcknowledgeAlertMutation,
  useAlertsQuery,
  useResolveAlertMutation,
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
import { cn } from "@/lib/utils";
import { hasPermission, getPermissionLabel, getRoleLabel } from "@/lib/permissions";
import type { Alert, AlertSeverity, AlertStatus } from "@/types/alerts";

const SEVERITY_VARIANT_MAP: Record<AlertSeverity, "rose" | "amber" | "neutral"> = {
  CRITICAL: "rose",
  WARNING: "amber",
  INFO: "neutral",
};

const SEVERITY_ICON_MAP: Record<AlertSeverity, typeof AlertTriangle> = {
  CRITICAL: ShieldAlert,
  WARNING: AlertTriangle,
  INFO: Info,
};

const STATUS_VARIANT_MAP: Record<AlertStatus, "rose" | "amber" | "emerald" | "neutral"> = {
  NEW: "rose",
  ACKNOWLEDGED: "amber",
  RESOLVED: "emerald",
};

export function Alerts() {
  const { user } = useAuth();
  const [searchTerm, setSearchTerm] = useState("");
  const [severityFilter, setSeverityFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [categoryFilter, setCategoryFilter] = useState<string>("");
  const [selectedAlert, setSelectedAlert] = useState<Alert | null>(null);
  const [resolutionNotes, setResolutionNotes] = useState("");

  const { data: alerts, isLoading, isError } = useAlertsQuery({
    search: searchTerm || undefined,
    severity: (severityFilter as AlertSeverity) || undefined,
    status: (statusFilter as AlertStatus) || undefined,
    category: categoryFilter || undefined,
  });

  const { data: allAlerts } = useAlertsQuery();
  const uniqueCategories = Array.from(
    new Set((allAlerts ?? alerts)?.map((a) => a.category) || [])
  );
  const unreadCount = alerts?.filter((a) => a.status === "NEW").length || 0;
  const acknowledgeAlert = useAcknowledgeAlertMutation();
  const resolveAlert = useResolveAlertMutation();
  const actionError = acknowledgeAlert.error ?? resolveAlert.error;

  if (!user) {
    return null;
  }

  const canAcknowledge = hasPermission(user.role, "ACKNOWLEDGE_ALERT");
  const canResolve = hasPermission(user.role, "RESOLVE_ALERT");

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-64 rounded-lg bg-slate-200 animate-pulse" />
        <div className="grid grid-cols-1 gap-4">
          {Array.from({ length: 5 }).map((_, idx) => (
            <div key={idx} className="h-24 rounded-xl bg-white border border-slate-200 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  if (isError || !alerts) {
    return (
      <Card className="border-rose-200 bg-rose-50/40">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-rose-800">
            <AlertTriangle className="h-4 w-4" />
            Unable to Load Alerts
          </CardTitle>
          <CardDescription className="text-rose-700">
            The alerts data could not be retrieved.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const handleAcknowledge = (alert: Alert) => {
    acknowledgeAlert.mutate(alert.id, {
      onSuccess: (updatedAlert) => {
        if (selectedAlert?.id === updatedAlert.id) {
          setSelectedAlert(updatedAlert);
        }
      },
    });
  };

  const handleResolve = (alert: Alert) => {
    setResolutionNotes("");
    setSelectedAlert(alert);
  };

  const handleConfirmResolve = () => {
    if (!selectedAlert) return;
    resolveAlert.mutate(
      { alertId: selectedAlert.id, resolutionNotes },
      { onSuccess: setSelectedAlert }
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Alerts & Notifications</h1>
            {unreadCount > 0 && (
              <Badge variant="rose">{unreadCount} New</Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Review operational alerts, acknowledge them, and record how issues were resolved.
          </p>
        </div>
      </div>

      {actionError && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          Alert action failed: {actionError.message}
        </p>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Filters</CardTitle>
          <CardDescription>Filter alerts by severity, status, or category</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
              <input
                type="text"
                placeholder="Search alerts..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
              />
            </div>
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Severities</option>
              <option value="CRITICAL">Critical</option>
              <option value="WARNING">Warning</option>
              <option value="INFO">Info</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Statuses</option>
              <option value="NEW">New</option>
              <option value="ACKNOWLEDGED">Acknowledged</option>
              <option value="RESOLVED">Resolved</option>
            </select>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
            >
              <option value="">All Categories</option>
              {uniqueCategories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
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
              <CardTitle>Alerts ({alerts.length})</CardTitle>
              <CardDescription>Operational notifications and safety issues</CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {alerts.map((alert) => {
              const SeverityIcon = SEVERITY_ICON_MAP[alert.severity];
              return (
                <div
                  key={alert.id}
                  className={cn(
                    "rounded-lg border p-4 space-y-3 transition-colors",
                    alert.status === "NEW" ? "border-rose-200 bg-rose-50/40" : "border-slate-200 bg-slate-50/50"
                  )}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <div className={cn("rounded-lg p-2", alert.severity === "CRITICAL" ? "bg-rose-100" : alert.severity === "WARNING" ? "bg-amber-100" : "bg-slate-100")}>
                        <SeverityIcon className={cn("h-4 w-4", alert.severity === "CRITICAL" ? "text-rose-600" : alert.severity === "WARNING" ? "text-amber-600" : "text-slate-600")} />
                      </div>
                      <div>
                        <h3 className="text-sm font-semibold text-slate-900">{alert.title}</h3>
                        <p className="text-xs text-slate-600">{alert.category}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={SEVERITY_VARIANT_MAP[alert.severity]}>
                        {alert.severity}
                      </Badge>
                      <Badge variant={STATUS_VARIANT_MAP[alert.status]}>
                        {alert.status}
                      </Badge>
                    </div>
                  </div>

                  <p className="text-sm text-slate-700">{alert.description}</p>

                  {(alert.related_bed_code || alert.related_case_id || alert.related_work_order_id) && (
                    <div className="flex flex-wrap gap-2 text-xs">
                      {alert.related_bed_code && (
                        <Badge variant="navy">Bed: {alert.related_bed_code}</Badge>
                      )}
                      {alert.related_case_id && (
                        <Badge variant="navy">Case: {alert.related_case_id}</Badge>
                      )}
                      {alert.related_work_order_id && (
                        <Badge variant="navy">WO: {alert.related_work_order_id}</Badge>
                      )}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                    <div className="flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {new Date(alert.created_at).toLocaleString()}
                    </div>
                    <div className="flex gap-2">
                      {alert.status === "NEW" && (
                        canAcknowledge ? (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleAcknowledge(alert)}
                            disabled={acknowledgeAlert.isPending}
                            className="text-xs"
                          >
                            {acknowledgeAlert.isPending && acknowledgeAlert.variables === alert.id
                              ? "Saving..."
                              : "Acknowledge"}
                          </Button>
                        ) : (
                          <DisabledButton
                            requiredPermission={getPermissionLabel("ACKNOWLEDGE_ALERT")}
                            requiredRole={getRoleLabel("BED_COORDINATOR")}
                            size="sm"
                            variant="ghost"
                            className="text-xs"
                          >
                            Acknowledge
                          </DisabledButton>
                        )
                      )}
                      {alert.status === "ACKNOWLEDGED" && (
                        canResolve ? (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleResolve(alert)}
                            className="text-xs"
                          >
                            Resolve
                          </Button>
                        ) : (
                          <DisabledButton
                            requiredPermission={getPermissionLabel("RESOLVE_ALERT")}
                            requiredRole={getRoleLabel("INSPECTOR")}
                            size="sm"
                            variant="ghost"
                            className="text-xs"
                          >
                            Resolve
                          </DisabledButton>
                        )
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setSelectedAlert(alert)}
                        className="text-xs"
                      >
                        Details
                      </Button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {selectedAlert && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <Card className="max-w-2xl w-full max-h-[90vh] overflow-y-auto">
            <CardHeader>
              <div className="flex items-start justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <Bell className="h-5 w-5 text-teal-600" />
                    {selectedAlert.title}
                  </CardTitle>
                  <CardDescription>{selectedAlert.category}</CardDescription>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setSelectedAlert(null);
                    setResolutionNotes("");
                  }}
                  className="text-slate-400 hover:text-slate-900"
                  aria-label="Close alert details"
                >
                  <XCircle className="h-4 w-4" />
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Severity</p>
                  <Badge variant={SEVERITY_VARIANT_MAP[selectedAlert.severity]}>
                    {selectedAlert.severity}
                  </Badge>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-1">Status</p>
                  <Badge variant={STATUS_VARIANT_MAP[selectedAlert.status]}>
                    {selectedAlert.status}
                  </Badge>
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 p-3">
                <p className="text-xs font-medium text-slate-500 mb-1">Description</p>
                <p className="text-sm text-slate-700">{selectedAlert.description}</p>
              </div>

              {(selectedAlert.related_bed_code || selectedAlert.related_case_id || selectedAlert.related_work_order_id) && (
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-medium text-slate-500 mb-2">Related Entities</p>
                  <div className="flex flex-wrap gap-2">
                    {selectedAlert.related_bed_code && (
                      <Badge variant="navy">Bed: {selectedAlert.related_bed_code}</Badge>
                    )}
                    {selectedAlert.related_case_id && (
                      <Badge variant="navy">Case: {selectedAlert.related_case_id}</Badge>
                    )}
                    {selectedAlert.related_work_order_id && (
                      <Badge variant="navy">WO: {selectedAlert.related_work_order_id}</Badge>
                    )}
                  </div>
                </div>
              )}

              {selectedAlert.acknowledged_by && (
                <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3">
                  <p className="text-xs font-medium text-amber-800 mb-1">Acknowledged By</p>
                  <p className="text-sm text-amber-900">{selectedAlert.acknowledged_by}</p>
                  <p className="text-xs text-amber-700">
                    {new Date(selectedAlert.acknowledged_at!).toLocaleString()}
                  </p>
                </div>
              )}

              {selectedAlert.resolved_by && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50/60 p-3">
                  <p className="text-xs font-medium text-emerald-800 mb-1">Resolved By</p>
                  <p className="text-sm text-emerald-900">{selectedAlert.resolved_by}</p>
                  <p className="text-xs text-emerald-700">
                    {new Date(selectedAlert.resolved_at!).toLocaleString()}
                  </p>
                  {selectedAlert.resolution_notes && (
                    <p className="text-sm text-emerald-900 mt-2">{selectedAlert.resolution_notes}</p>
                  )}
                </div>
              )}

              {selectedAlert.status === "ACKNOWLEDGED" && canResolve && (
                <div className="space-y-2">
                  <label htmlFor="resolution-notes" className="text-xs font-medium text-slate-700">
                    Resolution notes
                  </label>
                  <textarea
                    id="resolution-notes"
                    value={resolutionNotes}
                    onChange={(event) => setResolutionNotes(event.target.value)}
                    maxLength={1000}
                    rows={3}
                    placeholder="Describe what was checked or corrected."
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                  />
                  <Button
                    onClick={handleConfirmResolve}
                    disabled={resolutionNotes.trim().length < 3 || resolveAlert.isPending}
                  >
                    {resolveAlert.isPending ? "Saving..." : "Confirm resolution"}
                  </Button>
                </div>
              )}

              <div className="grid grid-cols-2 gap-4 text-xs text-slate-500">
                <div>
                  <p className="font-medium">Created</p>
                  <p>{new Date(selectedAlert.created_at).toLocaleString()}</p>
                </div>
                <div>
                  <p className="font-medium">Last Updated</p>
                  <p>{new Date(selectedAlert.updated_at).toLocaleString()}</p>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
