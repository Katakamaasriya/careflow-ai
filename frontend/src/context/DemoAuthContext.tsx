import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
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

const STORAGE_KEY = "careflow_demo_role";

interface DemoAuthContextValue {
  persona: DemoPersona;
  personas: DemoPersona[];
  setRole: (role: DemoRole) => void;
}

const DemoAuthContext = createContext<DemoAuthContextValue | undefined>(undefined);

function resolveInitialPersona(): DemoPersona {
  if (typeof window !== "undefined") {
    const saved = window.sessionStorage.getItem(STORAGE_KEY);
    const match = DEMO_PERSONAS.find((p) => p.role === saved);
    if (match) return match;
  }
  return DEMO_PERSONAS[0];
}

export function DemoAuthProvider({ children }: { children: ReactNode }) {
  const [persona, setPersona] = useState<DemoPersona>(resolveInitialPersona);

  useEffect(() => {
    setApiDemoPersona(persona);
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem(STORAGE_KEY, persona.role);
    }
  }, [persona]);

  const setRole = (role: DemoRole) => {
    const found = DEMO_PERSONAS.find((p) => p.role === role);
    if (found) setPersona(found);
  };

  return (
    <DemoAuthContext.Provider value={{ persona, personas: DEMO_PERSONAS, setRole }}>
      {children}
    </DemoAuthContext.Provider>
  );
}

export function useDemoAuth(): DemoAuthContextValue {
  const ctx = useContext(DemoAuthContext);
  if (!ctx) {
    throw new Error("useDemoAuth must be used within DemoAuthProvider");
  }
  return ctx;
}
