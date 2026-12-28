import {
  Activity,
  AlertTriangle,
  BedDouble,
  Bell,
  Bot,
  Building2,
  ClipboardCheck,
  FileSearch,
  LayoutDashboard,
  Menu,
  PlugZap,
  ShieldCheck,
  Sparkles,
  UserCheck,
  X,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { useAlertsQuery, useHealthQuery } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { isReadOnly } from "@/lib/permissions";
import { cn } from "@/lib/utils";

interface NavItem {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Overview Dashboard", icon: LayoutDashboard },
  { to: "/beds", label: "Bed Management", icon: BedDouble },
  { to: "/wards", label: "Ward Management", icon: Building2 },
  { to: "/agents", label: "AI Agent Control Center", icon: Bot },
  { to: "/work-orders", label: "Housekeeping Work Orders", icon: Sparkles },
  { to: "/inspections", label: "Inspection & Approvals", icon: ClipboardCheck },
  { to: "/exceptions", label: "Exception Management", icon: AlertTriangle },
  { to: "/alerts", label: "Alerts & Notifications", icon: Bell },
  { to: "/audit-logs", label: "Audit & Activity Logs", icon: FileSearch },
  { to: "/connectors", label: "Connector Health", icon: PlugZap },
];

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const { user, logout } = useAuth();
  const { data: health, isError: healthError } = useHealthQuery();
  const { data: alerts } = useAlertsQuery();
  const unreadAlertCount = alerts?.filter((alert) => alert.status === "NEW").length ?? 0;

  if (!user) {
    return null;
  }

  const persona = user;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col lg:flex-row">
      {/* Mobile / Tablet backdrop */}
      {mobileNavOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden"
          onClick={() => setMobileNavOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Deep Navy Sidebar */}
      <aside
        aria-label="Primary Navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-40 w-72 bg-navy-900 text-slate-100 flex flex-col border-r border-slate-800 transition-transform duration-200 lg:static lg:translate-x-0",
          mobileNavOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex items-center justify-between px-5 py-5 border-b border-slate-800">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-600 text-white shadow-sm">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-white">CareFlow AI</div>
              <div className="text-[11px] font-medium text-teal-400">
                Hospital Operations
              </div>
            </div>
          </div>
          <button
            type="button"
            className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
            onClick={() => setMobileNavOpen(false)}
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={() => setMobileNavOpen(false)}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-teal-600 text-white shadow-sm"
                      : "text-slate-300 hover:bg-navy-800 hover:text-white"
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-4 space-y-2.5 text-xs">
          <div className="rounded-lg bg-slate-800/80 border border-slate-700 p-3 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-slate-400 font-medium">Policy Guardrail</span>
              <Badge variant="navy" className="text-[10px]">
                {health?.policy_version ?? "v1.0.0"}
              </Badge>
            </div>
            <p className="text-[11px] leading-relaxed text-slate-300">
              AI proposes actions; deterministic policy & authorized human sign-off authorize writes.
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Persistent top bar */}
        {health?.is_demonstration_data && health.environment !== "production" && (
          <div
            role="status"
            className="bg-amber-50 border-b border-amber-200 px-4 sm:px-6 py-1.5 text-center text-[11px] font-medium tracking-wide text-amber-900"
          >
            {health.synthetic_notice || "DEMONSTRATION DATA — SYNTHETIC ONLY"}
          </div>
        )}
        <header className="sticky top-0 z-20 bg-white border-b border-slate-200 px-4 sm:px-6 py-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 lg:hidden"
                onClick={() => setMobileNavOpen(true)}
                aria-label="Open navigation menu"
              >
                <Menu className="h-4 w-4" />
              </button>

              <div className="hidden sm:flex items-center gap-1.5 text-xs">
                <Activity className="h-3.5 w-3.5 text-slate-400" />
                {health ? (
                  <Badge variant="emerald">
                    Backend + Database {health.infrastructure?.database.status === "connected" ? "Online" : "Degraded"}
                  </Badge>
                ) : healthError ? (
                  <Badge variant="neutral">Backend Offline</Badge>
                ) : (
                  <Badge variant="neutral">Checking Backend…</Badge>
                )}
                {isReadOnly(persona.role) && (
                  <Badge variant="navy">Read-Only Mode</Badge>
                )}
              </div>
            </div>

            {/* User Info & Logout */}
            <div className="flex items-center gap-3">
              <NavLink
                to="/alerts"
                className={({ isActive }) =>
                  cn(
                    "relative rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 transition-colors",
                    isActive && "bg-teal-50 border-teal-200 text-teal-700"
                  )
                }
                aria-label="View alerts"
              >
                <Bell className="h-4 w-4" />
                {unreadAlertCount > 0 && (
                  <span className="absolute -top-1 -right-1 h-4 min-w-4 rounded-full bg-rose-500 px-1 text-[10px] font-medium text-white flex items-center justify-center">
                    {unreadAlertCount}
                  </span>
                )}
              </NavLink>
              <div className="flex items-center gap-2.5">
                <UserCheck className="h-4 w-4 text-teal-600 shrink-0" />
                <div className="text-right">
                  <p className="text-xs font-medium text-slate-700">{persona?.displayName}</p>
                  <p className="text-[10px] text-slate-500">{persona?.roleLabel}</p>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={logout}
                  className="text-xs text-slate-600 hover:text-rose-600"
                >
                  Sign Out
                </Button>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
