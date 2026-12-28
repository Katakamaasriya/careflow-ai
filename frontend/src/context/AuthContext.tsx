import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { setApiDemoPersona } from "@/api/client";
import type { DemoPersona, DemoRole } from "@/types/careflow";

export const DEMO_PERSONAS: DemoPersona[] = [
  {
    actor: "demo.coordinator@careflow.local",
    role: "BED_COORDINATOR",
    displayName: "Maya Patel",
    roleLabel: "Bed Coordinator",
    scopeSummary: "Monitor turnover pipeline, trigger synthetic events, triage escalations",
  },
  {
    actor: "demo.housekeeping@careflow.local",
    role: "HOUSEKEEPING_SUPERVISOR",
    displayName: "Carlos Rivera",
    roleLabel: "Housekeeping Supervisor",
    scopeSummary: "Manage work orders, assign staff, update cleaning progress",
  },
  {
    actor: "demo.inspector@careflow.local",
    role: "INSPECTOR",
    displayName: "Dr. Elena Vance",
    roleLabel: "Inspector",
    scopeSummary: "Record inspection evidence and approve/reject bed readiness",
  },
  {
    actor: "demo.admin@careflow.local",
    role: "OPERATIONS_ADMIN",
    displayName: "Jordan Kim",
    roleLabel: "Operations Admin",
    scopeSummary: "Manage kill switch, queue pause, and connector fault simulation",
  },
  {
    actor: "demo.auditor@careflow.local",
    role: "AUDITOR",
    displayName: "Samira Al-Mansoor",
    roleLabel: "Auditor",
    scopeSummary: "Read-only review of audit logs, policy versions, and read-back receipts",
  },
];

const DEMO_CREDENTIALS: Record<DemoRole, { username: string; password: string }> = {
  BED_COORDINATOR: { username: "coordinator", password: "demo123" },
  HOUSEKEEPING_SUPERVISOR: { username: "housekeeping", password: "demo123" },
  INSPECTOR: { username: "inspector", password: "demo123" },
  OPERATIONS_ADMIN: { username: "admin", password: "demo123" },
  AUDITOR: { username: "auditor", password: "demo123" },
};

const STORAGE_KEY = "careflow_auth_token";
const USER_KEY = "careflow_user";

function readStoredPersona(): DemoPersona | null {
  if (typeof window === "undefined") return null;
  try {
    const token = window.localStorage.getItem(STORAGE_KEY);
    const rawUser = window.localStorage.getItem(USER_KEY);
    if (!token || !rawUser) {
      window.localStorage.removeItem(STORAGE_KEY);
      window.localStorage.removeItem(USER_KEY);
      return null;
    }

    const parsed: unknown = JSON.parse(rawUser);
    if (
      typeof parsed !== "object" ||
      parsed === null ||
      !("role" in parsed) ||
      !("actor" in parsed) ||
      typeof parsed.role !== "string" ||
      typeof parsed.actor !== "string"
    ) {
      throw new Error("Stored CareFlow session is invalid.");
    }

    const persona = DEMO_PERSONAS.find((candidate) => candidate.role === parsed.role);
    const sessionToken = /^local-demo-session:([^:]+):(\d+)$/.exec(token);
    const issuedAt = sessionToken ? Number(sessionToken[2]) : NaN;
    if (
      !persona ||
      parsed.actor !== persona.actor ||
      sessionToken?.[1] !== persona.role ||
      !Number.isSafeInteger(issuedAt) ||
      issuedAt <= 0 ||
      issuedAt > Date.now()
    ) {
      throw new Error("Stored CareFlow session is invalid.");
    }

    return persona;
  } catch {
    window.localStorage.removeItem(STORAGE_KEY);
    window.localStorage.removeItem(USER_KEY);
    return null;
  }
}

interface AuthContextValue {
  isAuthenticated: boolean;
  user: DemoPersona | null;
  login: (username: string, password: string, role: DemoRole) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<DemoPersona | null>(readStoredPersona);
  const isAuthenticated = user !== null;
  const navigate = useNavigate();

  useEffect(() => {
    setApiDemoPersona(user);
  }, [user]);

  const login = async (username: string, password: string, role: DemoRole) => {
    const expectedCreds = DEMO_CREDENTIALS[role];

    if (username !== expectedCreds.username || password !== expectedCreds.password) {
      throw new Error("Invalid credentials");
    }

    const persona = DEMO_PERSONAS.find((p) => p.role === role);
    if (!persona) {
      throw new Error("Invalid role");
    }

    // Local demonstration authentication only. This is not a production identity token.
    const token = `local-demo-session:${role}:${Date.now()}`;
    localStorage.setItem(STORAGE_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(persona));

    setUser(persona);
    navigate("/", { replace: true });
  };

  const logout = () => {
    localStorage.removeItem(STORAGE_KEY);
    localStorage.removeItem(USER_KEY);
    setUser(null);
    setApiDemoPersona(null);
    navigate("/login", { replace: true });
  };

  return (
    <AuthContext.Provider value={{ isAuthenticated, user, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { isAuthenticated } = useAuth();

  if (!isAuthenticated) {
    return null; // Will be handled by the routing logic
  }

  return <>{children}</>;
}
