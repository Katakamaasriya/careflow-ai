import {
  AlertTriangle,
  BedDouble,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Info,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  UserCheck,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useDashboardSummaryQuery } from "@/api/queries";
import {
  AiAdvisoryTag,
  SourceFactTag,
  WorkflowStateBadge,
} from "@/components/layout/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";

interface KpiCardConfig {
  label: string;
  value: number;
  subtext: string;
  icon: typeof BedDouble;
  accentClass: string;
}

export function OverviewDashboard() {
  const { user } = useAuth();
  const { data, isLoading, isError, isFetching, refetch } = useDashboardSummaryQuery();

  if (!user) {
    return null;
  }

  if (isLoading) {
    return (
      <div className="space-y-6" aria-busy="true" aria-label="Loading overview dashboard">
        <div className="h-8 w-64 rounded-lg bg-slate-200 animate-pulse" />
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, idx) => (
            <div key={idx} className="h-28 rounded-xl bg-white border border-slate-200 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  if (isError || !data) {
    return (
      <Card className="border-rose-200 bg-rose-50/40">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-rose-800">
            <AlertTriangle className="h-4 w-4" />
            Unable to Load Overview Dashboard
          </CardTitle>
          <CardDescription className="text-rose-700">
            The synthetic operational summary could not be retrieved. Retry or check backend health.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="secondary" size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </Button>
        </CardContent>
      </Card>
    );
  }

  const { kpis, pipeline_stages, turnover_trends, recent_activity } = data;

  const kpiCards: KpiCardConfig[] = [
    {
      label: "Total Beds",
      value: kpis.total_beds,
      subtext: "Synthetic capacity across 4 wards",
      icon: BedDouble,
      accentClass: "text-slate-700 bg-slate-100",
    },
    {
      label: "Occupied Beds",
      value: kpis.occupied_beds,
      subtext: "Active synthetic encounters",
      icon: UserCheck,
      accentClass: "text-slate-700 bg-slate-100",
    },
    {
      label: "Confirmed Vacant Beds",
      value: kpis.confirmed_vacant_beds,
      subtext: "Physical vacancy verified",
      icon: CheckCircle2,
      accentClass: "text-teal-700 bg-teal-50",
    },
    {
      label: "Cleaning Pending",
      value: kpis.cleaning_pending,
      subtext: "Work order queued for staff",
      icon: Clock,
      accentClass: "text-amber-700 bg-amber-50",
    },
    {
      label: "Cleaning In Progress",
      value: kpis.cleaning_in_progress,
      subtext: "Active housekeeping turnaround",
      icon: Sparkles,
      accentClass: "text-teal-700 bg-teal-50",
    },
    {
      label: "Awaiting Inspection",
      value: kpis.awaiting_inspection,
      subtext: "Requires authorized staff sign-off",
      icon: ClipboardCheck,
      accentClass: "text-amber-700 bg-amber-50",
    },
    {
      label: "Verified Ready Beds",
      value: kpis.verified_ready_beds,
      subtext: "Read-back verification passed",
      icon: CheckCircle2,
      accentClass: "text-emerald-700 bg-emerald-50",
    },
    {
      label: "Open Exceptions",
      value: kpis.open_exceptions,
      subtext: "Escalated for staff review",
      icon: ShieldAlert,
      accentClass: "text-rose-700 bg-rose-50",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              Overview Dashboard
            </h1>
            <Badge variant={data.data_source_mode === "live_api" ? "emerald" : "teal"}>
              {data.data_source_mode === "live_api"
                ? "Live Backend Metrics"
                : "Synthetic Preview Dataset"}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            HealthFlow post-discharge bed turnover operations — synthetic demonstration metrics only.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => refetch()}
            disabled={isFetching}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`} />
            Refresh Metrics
          </Button>
        </div>
      </div>

      {/* Synthetic Data & Persona Scope Callout */}
      <div className="rounded-xl border border-teal-200 bg-teal-50/60 px-4 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs text-teal-900">
        <div className="flex items-start sm:items-center gap-2">
          <Info className="h-4 w-4 text-teal-700 shrink-0 mt-0.5 sm:mt-0" />
          <span>
            <strong>Synthetic Demonstration Only:</strong> All bed counts, timestamps, and workflow
            events represent simulated hospital operations. Authoritative facts are displayed
            separately from AI proposals.
          </span>
        </div>
        <span className="text-teal-800 font-medium shrink-0">
          Active Role: {user.roleLabel}
        </span>
      </div>

      {/* 8 Operational KPI Cards */}
      <section aria-label="Bed Turnover KPIs">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {kpiCards.map((kpi) => {
            const Icon = kpi.icon;
            return (
              <Card key={kpi.label} className="hover:border-slate-300 transition-colors">
                <CardContent className="p-5 flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <p className="text-xs font-medium text-slate-500">{kpi.label}</p>
                    <p className="text-2xl font-semibold tracking-tight text-slate-900">
                      {kpi.value}
                    </p>
                    <p className="text-xs text-slate-500">{kpi.subtext}</p>
                  </div>
                  <div className={`rounded-lg p-2.5 ${kpi.accentClass}`}>
                    <Icon className="h-4 w-4" />
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Operational KPI Charts */}
      <section aria-label="Operational KPI Charts" className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle>Bed Turnover Stage Distribution (Synthetic)</CardTitle>
                <CardDescription>
                  Current synthetic beds grouped by operational readiness stage
                </CardDescription>
              </div>
              <Badge variant="neutral">16 Beds</Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={240} minHeight={220}>
                <BarChart
                  data={pipeline_stages}
                  margin={{ top: 8, right: 12, left: -16, bottom: 16 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                  <XAxis
                    dataKey="stage"
                    tick={{ fontSize: 11, fill: "#475569" }}
                    interval={0}
                    angle={-15}
                    textAnchor="end"
                    height={52}
                  />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#475569" }} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: "8px",
                      border: "1px solid #E2E8F0",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="count" name="Beds" fill="#0D9488" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle>Vacancy-to-Ready Latency & SLA (Synthetic)</CardTitle>
                <CardDescription>
                  Median turnover: {kpis.median_vacancy_to_ready_minutes} min · SLA compliance:{" "}
                  {kpis.housekeeping_sla_compliance_pct}%
                </CardDescription>
              </div>
              <Badge variant="emerald">SLA Target ≥ 90%</Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={240} minHeight={220}>
                <AreaChart
                  data={turnover_trends}
                  margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                  <XAxis dataKey="window" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: "8px",
                      border: "1px solid #E2E8F0",
                      fontSize: "12px",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="median_minutes"
                    name="Median Minutes"
                    stroke="#0F172A"
                    fill="#CBD5E1"
                    fillOpacity={0.35}
                    strokeWidth={2}
                  />
                  <Area
                    type="monotone"
                    dataKey="sla_compliance_pct"
                    name="SLA Compliance (%)"
                    stroke="#0D9488"
                    fill="#99F6E4"
                    fillOpacity={0.35}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </section>

      {/* Recent Workflow Activity */}
      <Card>
        <CardHeader>
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <CardTitle>Recent Workflow Activity</CardTitle>
              <CardDescription>
                Authoritative connector facts separated from AI agent recommendations & deterministic policy decisions
              </CardDescription>
            </div>
            <Badge variant="neutral">Policy {data.policy_version}</Badge>
          </div>
        </CardHeader>
        <CardContent>
          {recent_activity.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
              No synthetic workflow cases recorded yet.
            </div>
          ) : (
            <div className="space-y-3">
              {recent_activity.map((item) => (
                <div
                  key={item.case_id}
                  className="rounded-lg border border-slate-200 bg-slate-50/50 p-4 space-y-2.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">
                        {item.case_number}
                      </span>
                      <Badge variant="navy">{item.bed_code}</Badge>
                      <span className="text-xs text-slate-500">Ward {item.ward_code}</span>
                      <WorkflowStateBadge state={item.current_state} />
                      {item.requires_human_approval && (
                        <Badge variant="amber">Human Approval Gate</Badge>
                      )}
                    </div>
                    <span className="text-xs text-slate-500 font-mono">
                      corr: {item.correlation_id.slice(0, 8)}…
                    </span>
                  </div>

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 text-xs">
                    <div className="rounded-md border border-emerald-200/70 bg-white p-2.5 space-y-1">
                      <SourceFactTag />
                      <p className="text-slate-700 leading-relaxed">{item.authoritative_fact}</p>
                    </div>
                    <div className="rounded-md border border-amber-200/70 bg-white p-2.5 space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-1">
                        <AiAdvisoryTag />
                        <span className="text-[11px] font-medium text-slate-600">
                          Agent: {item.current_agent}
                        </span>
                      </div>
                      <p className="text-slate-700 leading-relaxed">{item.ai_recommendation}</p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs text-slate-600">
                    <span>
                      <strong>Policy Gateway:</strong> {item.policy_decision}
                    </span>
                    <span>{new Date(item.updated_at).toLocaleString()}</span>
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
