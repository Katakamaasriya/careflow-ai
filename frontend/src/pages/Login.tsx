import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { Activity, AlertCircle, ArrowRight, LockKeyhole, ShieldCheck, UserRound } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import type { DemoRole } from "@/types/careflow";

const DEMO_CREDENTIALS: Record<DemoRole, { username: string; password: string }> = {
  BED_COORDINATOR: { username: "coordinator", password: "demo123" },
  HOUSEKEEPING_SUPERVISOR: { username: "housekeeping", password: "demo123" },
  INSPECTOR: { username: "inspector", password: "demo123" },
  OPERATIONS_ADMIN: { username: "admin", password: "demo123" },
  AUDITOR: { username: "auditor", password: "demo123" },
};

const ROLE_INFO: Record<DemoRole, { label: string; description: string }> = {
  BED_COORDINATOR: {
    label: "Bed Coordinator",
    description: "Confirm vacancy and maintain accurate bed occupancy.",
  },
  HOUSEKEEPING_SUPERVISOR: {
    label: "Housekeeping Supervisor",
    description: "Assign work orders and coordinate cleaning progress.",
  },
  INSPECTOR: {
    label: "Inspector",
    description: "Record inspection evidence and verify readiness.",
  },
  OPERATIONS_ADMIN: {
    label: "Operations Admin",
    description: "Manage authorized operational controls and oversight.",
  },
  AUDITOR: {
    label: "Auditor",
    description: "Review operational records and audit history.",
  },
};

const ROLES = Object.keys(ROLE_INFO) as DemoRole[];

export function Login() {
  const { login, isAuthenticated } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [selectedRole, setSelectedRole] = useState<DemoRole | "">("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  function handleRoleChange(role: DemoRole | "") {
    setSelectedRole(role);
    setError("");
    if (role) {
      const credentials = DEMO_CREDENTIALS[role];
      setUsername(credentials.username);
      setPassword(credentials.password);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    if (!username.trim() || !password || !selectedRole) {
      setError("Enter your username and password, then choose a role.");
      return;
    }

    setIsLoading(true);
    try {
      await login(username.trim(), password, selectedRole);
    } catch {
      setError("Invalid credentials. Please check the selected role and try again.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-slate-950 px-4 py-6 sm:px-8 sm:py-10">
      <div className="mx-auto grid min-h-[min(760px,calc(100vh-3rem))] w-full max-w-6xl overflow-hidden rounded-3xl bg-white shadow-2xl shadow-slate-950/30 lg:grid-cols-[1.02fr_0.98fr]">
        <section className="relative flex flex-col justify-between overflow-hidden bg-gradient-to-br from-teal-950 via-teal-900 to-slate-900 p-7 text-white sm:p-10 lg:p-12">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-32 -top-32 h-96 w-96 rounded-full border border-white/10"
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full border border-white/10"
          />

          <div className="relative">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-400 text-teal-950 shadow-lg shadow-black/20">
                <ShieldCheck className="h-7 w-7" aria-hidden="true" />
              </div>
              <div>
                <p className="text-xl font-semibold tracking-tight">CareFlow AI</p>
                <p className="text-xs font-medium tracking-wide text-teal-200">
                  HOSPITAL OPERATIONS
                </p>
              </div>
            </div>

            <div className="mt-14 max-w-lg sm:mt-20">
              <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-teal-100/20 bg-white/5 px-3 py-1.5 text-xs font-medium text-teal-100">
                <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                Bed turnover coordination
              </p>
              <h1 className="text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">
                Operational clarity, from vacancy to ready.
              </h1>
              <p className="mt-4 max-w-md text-sm leading-6 text-teal-100/80 sm:text-base">
                Coordinate bed availability, housekeeping, inspections, and readiness
                verification in one shared workspace.
              </p>
            </div>
          </div>

          <div className="relative mt-12 border-t border-white/15 pt-5 text-xs leading-5 text-teal-100/70">
            A non-clinical operations platform. Access to actions depends on your assigned role.
          </div>
        </section>

        <section className="flex items-center justify-center px-5 py-9 sm:px-10 sm:py-12 lg:px-14">
          <div className="w-full max-w-md">
            <div className="mb-8">
              <p className="text-sm font-semibold text-teal-700">Welcome back</p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
                Sign in
              </h2>
              <p className="mt-2 text-sm text-slate-600">
                Use your account details to access the operations workspace.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-5">
              <div>
                <label htmlFor="role" className="mb-1.5 block text-sm font-medium text-slate-700">
                  Role
                </label>
                <select
                  id="role"
                  required
                  value={selectedRole}
                  onChange={(event) => handleRoleChange(event.target.value as DemoRole | "")}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-3 text-sm text-slate-900 outline-none transition focus:border-teal-700 focus:ring-4 focus:ring-teal-700/10"
                >
                  <option value="">Select your role</option>
                  {ROLES.map((role) => (
                    <option key={role} value={role}>
                      {ROLE_INFO[role].label}
                    </option>
                  ))}
                </select>
                {selectedRole && (
                  <p className="mt-1.5 text-xs text-slate-500">
                    {ROLE_INFO[selectedRole].description}
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="username"
                  className="mb-1.5 block text-sm font-medium text-slate-700"
                >
                  Username or email
                </label>
                <div className="relative">
                  <UserRound
                    className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    id="username"
                    type="text"
                    autoComplete="username"
                    autoCapitalize="none"
                    required
                    value={username}
                    onChange={(event) => setUsername(event.target.value)}
                    placeholder="Enter your username or email"
                    className="w-full rounded-xl border border-slate-300 py-3 pl-10 pr-3.5 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-teal-700 focus:ring-4 focus:ring-teal-700/10"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="password"
                  className="mb-1.5 block text-sm font-medium text-slate-700"
                >
                  Password
                </label>
                <div className="relative">
                  <LockKeyhole
                    className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    id="password"
                    type="password"
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    placeholder="Enter your password"
                    className="w-full rounded-xl border border-slate-300 py-3 pl-10 pr-3.5 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-teal-700 focus:ring-4 focus:ring-teal-700/10"
                  />
                </div>
              </div>

              {error && (
                <div
                  role="alert"
                  className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <p>{error}</p>
                </div>
              )}

              <Button
                type="submit"
                className="w-full rounded-xl py-3 text-sm"
                disabled={isLoading}
              >
                {isLoading ? "Signing in..." : "Continue"}
                {!isLoading && <ArrowRight className="h-4 w-4" aria-hidden="true" />}
              </Button>
            </form>

            <p className="mt-5 text-center text-xs text-slate-500">
              Select a role to fill local development credentials, or enter credentials manually.
            </p>

            <div className="mt-8 border-t border-slate-200 pt-5">
              <p className="text-xs leading-5 text-slate-500">
                Environment notice: this workspace uses synthetic operational data and simulated
                hospital integrations. It is not connected to live hospital systems.
              </p>
            </div>
          </div>
        </section>
      </div>
      <p className="mx-auto mt-5 max-w-6xl text-center text-xs text-slate-400">
        CareFlow AI · Hospital Operations
      </p>
    </main>
  );
}
