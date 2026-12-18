import { useState } from "react";
import { Navigate } from "react-router-dom";
import { ShieldCheck, User, Lock, AlertCircle } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { DemoRole } from "@/types/careflow";

const DEMO_CREDENTIALS: Record<DemoRole, { username: string; password: string }> = {
  BED_COORDINATOR: { username: "coordinator", password: "demo123" },
  HOUSEKEEPING_SUPERVISOR: { username: "housekeeping", password: "demo123" },
  INSPECTOR: { username: "inspector", password: "demo123" },
  OPERATIONS_ADMIN: { username: "admin", password: "demo123" },
  AUDITOR: { username: "auditor", password: "demo123" },
};

const ROLE_INFO: Record<
  DemoRole,
  { label: string; description: string; icon: string }
> = {
  BED_COORDINATOR: {
    label: "Bed Coordinator",
    description: "Monitor turnover pipeline, trigger synthetic events, triage escalations",
    icon: "🏥",
  },
  HOUSEKEEPING_SUPERVISOR: {
    label: "Housekeeping Supervisor",
    description: "Manage work orders, assign staff, update cleaning progress",
    icon: "🧹",
  },
  INSPECTOR: {
    label: "Inspector",
    description: "Inspect beds, record evidence, and mark inspections as passed or failed",
    icon: "✓",
  },
  OPERATIONS_ADMIN: {
    label: "Operations Admin",
    description: "Manage kill switch, queue pause, and connector fault simulation",
    icon: "⚙️",
  },
  AUDITOR: {
    label: "Auditor",
    description: "Read-only review of audit logs, policy versions, and read-back receipts",
    icon: "📋",
  },
};

export function Login() {
  const { login, isAuthenticated } = useAuth();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [selectedRole, setSelectedRole] = useState<DemoRole | null>(null);
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");

    if (!username.trim() || !password.trim()) {
      setError("Please enter both username and password");
      return;
    }

    if (!selectedRole) {
      setError("Please select a role");
      return;
    }

    setIsLoading(true);

    try {
      await login(username, password, selectedRole);
    } catch (err) {
      setError("Invalid credentials. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleRoleSelect = (role: DemoRole) => {
    setSelectedRole(role);
    setError("");
  };

  const fillDemoCredentials = (role: DemoRole) => {
    const creds = DEMO_CREDENTIALS[role];
    setUsername(creds.username);
    setPassword(creds.password);
    setSelectedRole(role);
    setError("");
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-5xl">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="flex items-center justify-center gap-3 mb-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-teal-600 text-white shadow-lg">
              <ShieldCheck className="h-7 w-7" />
            </div>
            <div className="text-left">
              <h1 className="text-3xl font-bold tracking-tight text-slate-900">
                CareFlow AI
              </h1>
              <p className="text-sm text-teal-600 font-medium">
                HealthFlow Operations Platform
              </p>
            </div>
          </div>
          <p className="text-slate-600">
            Non-clinical hospital workflow automation with synthetic demonstration data
          </p>
          <Badge variant="amber" className="mt-3 font-semibold">
            DEMONSTRATION MODE — SYNTHETIC DATA ONLY
          </Badge>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          {/* Login Form */}
          <Card>
            <CardHeader>
              <CardTitle className="text-xl">Sign In</CardTitle>
              <CardDescription>
                Enter your credentials to access the platform
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label
                    htmlFor="username"
                    className="block text-sm font-medium text-slate-700 mb-1.5"
                  >
                    Username / Email
                  </label>
                  <div className="relative">
                    <User className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
                    <input
                      id="username"
                      type="text"
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      placeholder="Enter your username"
                      className="w-full rounded-lg border border-slate-200 pl-10 pr-3 py-2.5 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="password"
                    className="block text-sm font-medium text-slate-700 mb-1.5"
                  >
                    Password
                  </label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
                    <input
                      id="password"
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Enter your password"
                      className="w-full rounded-lg border border-slate-200 pl-10 pr-3 py-2.5 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                    />
                  </div>
                </div>

                {error && (
                  <div className="rounded-lg bg-rose-50 border border-rose-200 p-3 flex items-start gap-2">
                    <AlertCircle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
                    <p className="text-sm text-rose-800">{error}</p>
                  </div>
                )}

                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  className="w-full"
                  disabled={isLoading}
                >
                  {isLoading ? "Signing in..." : "Sign In"}
                </Button>
              </form>

              <div className="mt-6 pt-6 border-t border-slate-200">
                <p className="text-xs text-slate-500 text-center mb-3">
                  Demo Credentials (click to autofill):
                </p>
                <div className="grid grid-cols-1 gap-2">
                  {Object.entries(DEMO_CREDENTIALS).map(([role, creds]) => (
                    <button
                      key={role}
                      type="button"
                      onClick={() => fillDemoCredentials(role as DemoRole)}
                      className="text-left text-xs bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-lg px-3 py-2 transition-colors"
                    >
                      <span className="font-medium text-slate-700">
                        {creds.username}
                      </span>
                      <span className="text-slate-400"> / </span>
                      <span className="text-slate-500">{creds.password}</span>
                      <span className="text-slate-400 ml-2">({ROLE_INFO[role as DemoRole].label})</span>
                    </button>
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Role Selection */}
          <Card>
            <CardHeader>
              <CardTitle className="text-xl">Select Your Role</CardTitle>
              <CardDescription>
                Select your assigned role. All modules remain visible; actions depend on your permissions.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {(Object.keys(ROLE_INFO) as DemoRole[]).map((role) => {
                  const info = ROLE_INFO[role];
                  const isSelected = selectedRole === role;
                  return (
                    <button
                      key={role}
                      type="button"
                      onClick={() => handleRoleSelect(role)}
                      className={cn(
                        "w-full text-left rounded-lg border p-4 transition-all",
                        isSelected
                          ? "border-teal-600 bg-teal-50 ring-2 ring-teal-600 ring-offset-2"
                          : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                      )}
                    >
                      <div className="flex items-start gap-3">
                        <div className="text-2xl">{info.icon}</div>
                        <div className="flex-1">
                          <h3 className="font-semibold text-slate-900 text-sm">
                            {info.label}
                          </h3>
                          <p className="text-xs text-slate-600 mt-1">
                            {info.description}
                          </p>
                        </div>
                        {isSelected && (
                          <div className="h-5 w-5 rounded-full bg-teal-600 flex items-center justify-center">
                            <svg
                              className="h-3 w-3 text-white"
                              fill="none"
                              viewBox="0 0 24 24"
                              stroke="currentColor"
                            >
                              <path
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                strokeWidth={3}
                                d="M5 13l4 4L19 7"
                              />
                            </svg>
                          </div>
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>

              <div className="mt-6 pt-4 border-t border-slate-200">
                <p className="text-[11px] text-slate-500 leading-relaxed">
                  <strong>Note:</strong> This is a demonstration environment using synthetic
                  hospital data. All credentials are demo accounts for testing purposes.
                  Production systems would use enterprise authentication (Azure AD, SSO).
                </p>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Footer */}
        <div className="mt-8 text-center text-xs text-slate-500">
          <p>CareFlow AI — HealthFlow MVP v0.1.0</p>
          <p className="mt-1">© 2026 CareFlow AI. All rights reserved.</p>
        </div>
      </div>
    </div>
  );
}
