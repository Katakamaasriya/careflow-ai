import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "@/api/client";
import { AppRoutes } from "@/App";
import { AuthProvider } from "@/context/AuthContext";
import { SYNTHETIC_ALERTS } from "@/data/syntheticAlerts";
import { SYNTHETIC_BEDS } from "@/data/syntheticBeds";
import { SYNTHETIC_WORK_ORDERS } from "@/data/syntheticWorkOrders";

function mockOperationalApi(overrides: Record<string, unknown> = {}) {
  const responses: Record<string, unknown> = {
    "/dashboard/summary": {
      is_demonstration_data: true,
      data_source_mode: "live_api",
      policy_version: "healthflow-policy-v1.0.0",
      kpis: {
        total_beds: SYNTHETIC_BEDS.length,
        occupied_beds: 4,
        confirmed_vacant_beds: 8,
        cleaning_pending: 1,
        cleaning_in_progress: 1,
        awaiting_inspection: 1,
        verified_ready_beds: 2,
        open_exceptions: 1,
        median_vacancy_to_ready_minutes: 0,
        housekeeping_sla_compliance_pct: 100,
      },
      pipeline_stages: [],
      turnover_trends: [],
      recent_activity: [],
    },
    "/beds": SYNTHETIC_BEDS,
    "/wards": [],
    "/work-orders": SYNTHETIC_WORK_ORDERS,
    "/cases": [],
    "/inspections": [],
    "/alerts": SYNTHETIC_ALERTS,
    "/agents": [],
    "/agents/activity": [],
    "/exceptions": [],
    "/audit-logs": [],
    "/system/controls": {
      kill_switch_enabled: false,
      queue_paused: false,
      updated_by: null,
    },
    "/health": {
      status: "ok",
      app_name: "CareFlow AI",
      environment: "test",
      llm_provider: "mock",
      policy_version: "healthflow-policy-v1.0.0",
      demo_auth_enabled: true,
      kill_switch_enabled: false,
      queue_paused: false,
      is_demonstration_data: true,
      synthetic_notice: "Synthetic demo data only.",
      timestamp: new Date().toISOString(),
    },
    ...overrides,
  };
  vi.spyOn(apiClient, "get").mockImplementation((url) =>
    Promise.resolve({
      data: responses[url] ?? [],
    } as Awaited<ReturnType<typeof apiClient.get>>)
  );
}

function renderWithRouter(initialPath = "/") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialPath]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

beforeEach(() => {
  window.localStorage.clear();
  vi.restoreAllMocks();
});

afterEach(() => cleanup());

describe("CareFlow AI authentication and application routes", () => {
  it("redirects the root to the login page without a session", () => {
    renderWithRouter("/");

    expect(screen.getByText("CareFlow AI")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByLabelText("Role")).toBeInTheDocument();
    expect(screen.getByLabelText("Username or email")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
  });

  it.each([
    ["BED_COORDINATOR", "coordinator", "Maya Patel"],
    ["HOUSEKEEPING_SUPERVISOR", "housekeeping", "Carlos Rivera"],
    ["INSPECTOR", "inspector", "Dr. Elena Vance"],
    ["OPERATIONS_ADMIN", "admin", "Jordan Kim"],
    ["AUDITOR", "auditor", "Samira Al-Mansoor"],
  ] as const)(
    "authenticates the %s role into the overview dashboard",
    async (role, username, displayName) => {
      mockOperationalApi();
      const user = userEvent.setup();
      renderWithRouter("/");

      await user.selectOptions(screen.getByLabelText("Role"), role);
      expect(screen.getByLabelText("Username or email")).toHaveValue(username);
      expect(screen.getByLabelText("Password")).toHaveValue("demo123");
      await user.click(screen.getByRole("button", { name: "Continue" }));

      await waitFor(() => {
        expect(screen.getByRole("heading", { name: "Overview Dashboard" })).toBeInTheDocument();
        expect(screen.getByRole("link", { name: /Bed Management/i })).toBeInTheDocument();
      });
      expect(screen.getByText(displayName)).toBeInTheDocument();
      expect(window.localStorage.getItem("careflow_auth_token")).toContain(role);
    }
  );

  it("rejects incorrect credentials and does not enter the application", async () => {
    const user = userEvent.setup();
    renderWithRouter("/login");

    await user.selectOptions(screen.getByLabelText("Role"), "BED_COORDINATOR");
    await user.clear(screen.getByLabelText(/Password/i));
    await user.type(screen.getByLabelText(/Password/i), "wrong-password");
    await user.click(screen.getByRole("button", { name: "Continue" }));

    expect(await screen.findByText(/Invalid credentials/i)).toBeInTheDocument();
    expect(window.localStorage.getItem("careflow_auth_token")).toBeNull();
  });

  it.each([
    "/beds",
    "/wards",
    "/agents",
    "/work-orders",
    "/inspections",
    "/exceptions",
    "/alerts",
    "/audit-logs",
    "/connectors",
    "/demo-scenarios",
    "/unrecognized-protected-path",
  ])("blocks unauthenticated direct access to %s", (path) => {
    renderWithRouter(path);

    expect(screen.getByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Primary Navigation" })).not.toBeInTheDocument();
  });

  it("preserves a valid session on refresh and returns to login after sign-out", async () => {
    mockOperationalApi();
    const user = userEvent.setup();
    const firstRender = renderWithRouter("/");

    await user.selectOptions(screen.getByLabelText("Role"), "AUDITOR");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByRole("heading", { name: "Overview Dashboard" })).toBeInTheDocument();

    firstRender.unmount();
    renderWithRouter("/beds");
    expect(await screen.findByRole("heading", { name: "Bed Management" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Sign in" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Sign Out" }));
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(window.localStorage.getItem("careflow_auth_token")).toBeNull();
    expect(window.localStorage.getItem("careflow_user")).toBeNull();
  });

  it("clears malformed stored sessions before allowing protected access", () => {
    window.localStorage.setItem("careflow_auth_token", "not-a-valid-session");
    window.localStorage.setItem(
      "careflow_user",
      JSON.stringify({ actor: "demo.auditor@careflow.local", role: "AUDITOR" })
    );

    renderWithRouter("/beds");

    expect(screen.getByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(window.localStorage.getItem("careflow_auth_token")).toBeNull();
    expect(window.localStorage.getItem("careflow_user")).toBeNull();
  });

  it("allows the Bed Coordinator to confirm vacancy and routes next step to housekeeping", async () => {
    mockOperationalApi();
    const sampleBed = SYNTHETIC_BEDS.find((bed) => bed.occupancy_state === "OCCUPIED" && bed.restriction_status === "NONE");
    if (!sampleBed) throw new Error("Expected an unrestricted occupied bed");
    const patch = vi.spyOn(apiClient, "patch").mockResolvedValue({
      data: {
        ...sampleBed,
        occupancy_state: "VACANT",
        vacancy_confirmed: true,
        vacancy_confirmed_at: new Date().toISOString(),
      },
    });
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.selectOptions(screen.getByLabelText("Role"), "BED_COORDINATOR");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await user.click(await screen.findByRole("link", { name: /Bed Management/i }));

    const bedRow = screen.getByText(sampleBed.bed_code).closest("tr");
    expect(bedRow).not.toBeNull();
    await user.click(within(bedRow as HTMLElement).getByRole("button", { name: "Details" }));
    await user.click(screen.getByRole("button", { name: "Confirm physical vacancy" }));

    await waitFor(() => {
      expect(patch).toHaveBeenCalledWith(`/beds/${sampleBed.id}/confirm-vacancy`, {
        confirmed: true,
      });
    });
    expect(await screen.findByText(/Housekeeping Supervisor creates and assigns/i)).toBeInTheDocument();
  });

  it("saves a housekeeping status change through the API", async () => {
    mockOperationalApi();
    const updateWorkOrder = vi.spyOn(apiClient, "patch").mockResolvedValue({
      data: {
        id: "wo-001",
        work_order_code: "WO-2026-042",
        case_id: "case-001",
        case_number: "HF-2026-0101",
        bed_id: "bed-002",
        bed_code: "BED-4A-102",
        ward_code: "MED-4A",
        external_work_order_id: null,
        cleaning_category: "STANDARD_TERMINAL",
        status: "IN_PROGRESS",
        sla_due_at: "2026-12-17T12:00:00Z",
        sla_status: "ON_TRACK",
        assigned_staff: [],
        started_at: "2026-12-17T10:00:00Z",
        completed_at: null,
        created_at: "2026-12-17T09:00:00Z",
        updated_at: "2026-12-17T10:00:00Z",
      },
    });
    vi.spyOn(apiClient, "post").mockResolvedValue({
      data: {
        ...SYNTHETIC_WORK_ORDERS[0],
        status: "ASSIGNED",
        assigned_staff: [
          {
            staff_id: "hk-staff-001",
            staff_name: "Aisha Khan",
            role: "HOUSEKEEPING_STAFF",
            assigned_at: "2026-12-17T09:00:00Z",
            active: true,
          },
        ],
      },
    });
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.selectOptions(screen.getByLabelText("Role"), "HOUSEKEEPING_SUPERVISOR");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await user.click(await screen.findByRole("link", { name: /Housekeeping Work Orders/i }));

    const orderRow = screen.getByText("WO-2026-042").closest("tr");
    expect(orderRow).not.toBeNull();
    await user.click(within(orderRow as HTMLElement).getByRole("button", { name: "Details" }));
    await user.type(screen.getByLabelText("Staff ID"), "hk-staff-001");
    await user.type(screen.getByLabelText("Staff name"), "Aisha Khan");
    await user.click(screen.getByRole("button", { name: "Assign staff" }));
    await user.click(screen.getByRole("button", { name: "Mark In Progress" }));

    await waitFor(() => {
      expect(updateWorkOrder).toHaveBeenCalledWith("/work-orders/wo-001", {
        status: "IN_PROGRESS",
      });
    });
  });

  it("acknowledges an alert through the backend action", async () => {
    mockOperationalApi();
    const acknowledge = vi.spyOn(apiClient, "post").mockResolvedValue({
      data: {
        ...SYNTHETIC_ALERTS[0],
        status: "ACKNOWLEDGED",
        acknowledged_by: "demo.coordinator@careflow.local",
        acknowledged_at: "2026-12-18T07:00:00Z",
      },
    });
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.selectOptions(screen.getByLabelText("Role"), "BED_COORDINATOR");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await user.click(await screen.findByRole("link", { name: /Alerts & Notifications/i }));

    const alertCard = screen.getByText("SLA Breach Imminent").closest("div.rounded-lg.border");
    if (!alertCard) throw new Error("Expected alert card was not found");
    await user.click(within(alertCard as HTMLElement).getByRole("button", { name: "Acknowledge" }));

    await waitFor(() => {
      expect(acknowledge).toHaveBeenCalledWith("/alerts/alert-001/acknowledge");
    });
  });

  it("resolves an acknowledged alert with required notes", async () => {
    mockOperationalApi();
    const resolve = vi.spyOn(apiClient, "post").mockResolvedValue({
      data: {
        ...SYNTHETIC_ALERTS[2],
        status: "RESOLVED",
        resolved_by: "demo.inspector@careflow.local",
        resolved_at: "2026-12-18T07:00:00Z",
        resolution_notes: "Restriction was reviewed by authorized staff.",
      },
    });
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.selectOptions(screen.getByLabelText("Role"), "INSPECTOR");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await user.click(await screen.findByRole("link", { name: /Alerts & Notifications/i }));

    const alertCard = screen.getByText("Pending Inspection Approval").closest("div.rounded-lg.border");
    if (!alertCard) throw new Error("Expected acknowledged alert was not found");
    await user.click(within(alertCard as HTMLElement).getByRole("button", { name: "Resolve" }));
    const confirmResolution = screen.getByRole("button", { name: "Confirm resolution" });
    expect(confirmResolution).toBeDisabled();
    await user.type(
      screen.getByLabelText("Resolution notes"),
      "Restriction was reviewed by authorized staff."
    );
    await user.click(confirmResolution);

    await waitFor(() => {
      expect(resolve).toHaveBeenCalledWith("/alerts/alert-003/resolve", {
        resolution_notes: "Restriction was reviewed by authorized staff.",
      });
    });
  });

  it("shows a clear error when the backend rejects an alert action", async () => {
    mockOperationalApi();
    vi.spyOn(apiClient, "post").mockRejectedValue(new Error("Alert action was rejected."));
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.selectOptions(screen.getByLabelText("Role"), "BED_COORDINATOR");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await user.click(await screen.findByRole("link", { name: /Alerts & Notifications/i }));

    const alertCard = screen.getByText("SLA Breach Imminent").closest("div.rounded-lg.border");
    if (!alertCard) throw new Error("Expected alert card was not found");
    await user.click(within(alertCard as HTMLElement).getByRole("button", { name: "Acknowledge" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Alert action failed: Alert action was rejected."
    );
  });

  it("shows ward management and keeps development scenarios out of normal navigation", async () => {
    mockOperationalApi();
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.selectOptions(screen.getByLabelText("Role"), "OPERATIONS_ADMIN");
    await user.click(screen.getByRole("button", { name: "Continue" }));

    expect(await screen.findByRole("link", { name: /Ward Management/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Demo Scenarios/i })).not.toBeInTheDocument();
  });

  it("creates a configurable ward type through the ward management API", async () => {
    mockOperationalApi({
      "/ward-types": [
        { id: "type-general", code: "GENERAL", name: "General", active: true },
      ],
      "/wards": [],
    });
    const createWardType = vi.spyOn(apiClient, "post").mockResolvedValue({
      data: { id: "type-maternity", code: "MATERNITY", name: "Maternity", active: true },
    } as Awaited<ReturnType<typeof apiClient.post>>);
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.selectOptions(screen.getByLabelText("Role"), "OPERATIONS_ADMIN");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await user.click(await screen.findByRole("link", { name: /Ward Management/i }));
    await user.type(screen.getByLabelText("Ward type code"), "maternity");
    await user.type(screen.getByLabelText("Ward type name"), "Maternity");
    await user.click(screen.getByRole("button", { name: "Add type" }));

    await waitFor(() => {
      expect(createWardType).toHaveBeenCalledWith("/ward-types", {
        code: "MATERNITY",
        name: "Maternity",
      });
    });
  });
});
