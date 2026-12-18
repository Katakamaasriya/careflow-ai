import axios from "axios";
import type { DemoPersona } from "@/types/careflow";

const baseURL =
  import.meta.env.VITE_API_BASE_URL?.toString() || "http://localhost:8000/api/v1";

export const apiClient = axios.create({
  baseURL,
  timeout: 8000,
  headers: {
    "Content-Type": "application/json",
  },
});

let activePersona: DemoPersona | null = null;

function getStoredPersona(): DemoPersona | null {
  try {
    const stored = localStorage.getItem("careflow_user");
    return stored ? (JSON.parse(stored) as DemoPersona) : null;
  } catch {
    return null;
  }
}

export function setApiDemoPersona(persona: DemoPersona | null): void {
  activePersona = persona;
}

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem("careflow_auth_token");
  if (token) {
    config.headers.set("Authorization", `Bearer ${token}`);
  }
  const persona = activePersona ?? getStoredPersona();
  if (persona) {
    config.headers.set("X-Demo-Actor", persona.actor);
    config.headers.set("X-Demo-Role", persona.role);
  }
  return config;
});
