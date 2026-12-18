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
  it("shows the login page first with all five selectable roles", () => {
    renderWithRouter("/");

    expect(screen.getByRole("heading", { name: "CareFlow AI" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Select Your Role" })).toBeInTheDocument();
    expect(screen.getByText("Bed Coordinator")).toBeInTheDocument();
    expect(screen.getByText("Housekeeping Supervisor")).toBeInTheDocument();
    expect(screen.getByText("Inspector", { selector: "h3" })).toBeInTheDocument();
    expect(screen.getByText("Operations Admin")).toBeInTheDocument();
    expect(screen.getByText("Auditor")).toBeInTheDocument();
  });

  it("authenticates a selected demo role and opens the existing dashboard", async () => {
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("Offline in unit test"));
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.click(screen.getByRole("button", { name: /coordinator.*demo123.*Bed Coordinator/i }));
    await user.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(screen.getByText(/DEMONSTRATION DATA — SYNTHETIC ONLY/i)).toBeInTheDocument();
      expect(screen.getByRole("link", { name: /Bed Management/i })).toBeInTheDocument();
    });

    expect(window.localStorage.getItem("careflow_auth_token")).toContain("BED_COORDINATOR");
  });

  it("rejects incorrect credentials and does not enter the application", async () => {
    const user = userEvent.setup();
    renderWithRouter("/login");

    await user.click(screen.getByRole("button", { name: /coordinator.*demo123.*Bed Coordinator/i }));
    await user.clear(screen.getByLabelText(/Password/i));
    await user.type(screen.getByLabelText(/Password/i), "wrong-password");
    await user.click(screen.getByRole("button", { name: "Sign In" }));

    expect(await screen.findByText(/Invalid credentials/i)).toBeInTheDocument();
    expect(window.localStorage.getItem("careflow_auth_token")).toBeNull();
  });

  it("starts a cleaning work order from a confirmed vacant bed", async () => {
    const sampleBed = SYNTHETIC_BEDS.find((bed) => bed.bed_code === "BED-4A-102");
    if (!sampleBed) throw new Error("Expected synthetic demo bed was not found");
    const previousCaseId = sampleBed.active_case_id;
    sampleBed.active_case_id = null;
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("Use synthetic preview"));
    const createEvent = vi.spyOn(apiClient, "post").mockResolvedValue({
      data: {
        duplicate: false,
        case_id: "case-new",
        case_number: "HF-DEMO-001",
        current_state: "PLANNED",
        exception_type: null,
        exception_reason: null,
        work_order_id: "work-order-new",
      },
    });
    try {
      const user = userEvent.setup();
      renderWithRouter("/");

      await user.click(screen.getByRole("button", { name: /coordinator.*demo123.*Bed Coordinator/i }));
      await user.click(screen.getByRole("button", { name: "Sign In" }));
      await user.click(await screen.findByRole("link", { name: /Bed Management/i }));

      const bedRow = screen.getByText("BED-4A-102").closest("tr");
      expect(bedRow).not.toBeNull();
      await user.click(within(bedRow as HTMLElement).getByRole("button", { name: "Details" }));
      await user.click(screen.getByRole("button", { name: "Start cleaning" }));

      await waitFor(() => {
        expect(createEvent).toHaveBeenCalledWith(
          "/events",
          expect.objectContaining({
            event_type: "PATIENT_DISCHARGE_CONFIRMED",
            entity_id: "BED-4A-102",
            payload: expect.objectContaining({
              discharge_confirmed: true,
              physical_vacancy_confirmed: true,
            }),
          })
        );
      });
      expect(await screen.findByRole("status")).toHaveTextContent(
        "Cleaning work order created for BED-4A-102."
      );
    } finally {
      sampleBed.active_case_id = previousCaseId;
    }
  });

  it("saves a housekeeping status change through the API", async () => {
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("Use synthetic preview"));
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
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.click(
      screen.getByRole("button", { name: /housekeeping.*demo123.*Housekeeping Supervisor/i })
    );
    await user.click(screen.getByRole("button", { name: "Sign In" }));
    await user.click(await screen.findByRole("link", { name: /Housekeeping Work Orders/i }));

    const orderRow = screen.getByText("WO-2026-042").closest("tr");
    expect(orderRow).not.toBeNull();
    await user.click(within(orderRow as HTMLElement).getByRole("button", { name: "Details" }));
    await user.click(screen.getByRole("button", { name: "Mark In Progress" }));

    await waitFor(() => {
      expect(updateWorkOrder).toHaveBeenCalledWith("/work-orders/wo-001", {
        status: "IN_PROGRESS",
      });
    });
  });

  it("acknowledges an alert through the backend action", async () => {
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("Use synthetic preview"));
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

    await user.click(
      screen.getByRole("button", { name: /coordinator.*demo123.*Bed Coordinator/i })
    );
    await user.click(screen.getByRole("button", { name: "Sign In" }));
    await user.click(await screen.findByRole("link", { name: /Alerts & Notifications/i }));

    const alertCard = screen.getByText("SLA Breach Imminent").closest("div.rounded-lg.border");
    if (!alertCard) throw new Error("Expected alert card was not found");
    await user.click(within(alertCard as HTMLElement).getByRole("button", { name: "Acknowledge" }));

    await waitFor(() => {
      expect(acknowledge).toHaveBeenCalledWith("/alerts/alert-001/acknowledge");
    });
  });

  it("resolves an acknowledged alert with required notes", async () => {
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("Use synthetic preview"));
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

    await user.click(screen.getByRole("button", { name: /inspector.*demo123.*Inspector/i }));
    await user.click(screen.getByRole("button", { name: "Sign In" }));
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
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("Use synthetic preview"));
    vi.spyOn(apiClient, "post").mockRejectedValue(new Error("Alert action was rejected."));
    const user = userEvent.setup();
    renderWithRouter("/");

    await user.click(
      screen.getByRole("button", { name: /coordinator.*demo123.*Bed Coordinator/i })
    );
    await user.click(screen.getByRole("button", { name: "Sign In" }));
    await user.click(await screen.findByRole("link", { name: /Alerts & Notifications/i }));

    const alertCard = screen.getByText("SLA Breach Imminent").closest("div.rounded-lg.border");
    if (!alertCard) throw new Error("Expected alert card was not found");
    await user.click(within(alertCard as HTMLElement).getByRole("button", { name: "Acknowledge" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Alert action failed: Alert action was rejected."
    );
  });
});
