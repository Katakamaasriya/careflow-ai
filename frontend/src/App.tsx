import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { AgentControlCenter } from "@/pages/AgentControlCenter";
import { Alerts } from "@/pages/Alerts";
import { AuditLogs } from "@/pages/AuditLogs";
import { BedManagement } from "@/pages/BedManagement";
import { ConnectorHealth } from "@/pages/ConnectorHealth";
import { ExceptionManagement } from "@/pages/ExceptionManagement";
import { HousekeepingWorkOrders } from "@/pages/HousekeepingWorkOrders";
import { InspectionApprovals } from "@/pages/InspectionApprovals";
import { Login } from "@/pages/Login";
import { OverviewDashboard } from "@/pages/OverviewDashboard";
import { WardManagement } from "@/pages/WardManagement";

const defaultQueryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
    },
  },
});

function ProtectedRoutes() {
  const { isAuthenticated } = useAuth();

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<OverviewDashboard />} />
        <Route path="/beds" element={<BedManagement />} />
        <Route path="/wards" element={<WardManagement />} />
        <Route path="/agents" element={<AgentControlCenter />} />
        <Route path="/work-orders" element={<HousekeepingWorkOrders />} />
        <Route path="/inspections" element={<InspectionApprovals />} />
        <Route path="/exceptions" element={<ExceptionManagement />} />
        <Route path="/alerts" element={<Alerts />} />
        <Route path="/audit-logs" element={<AuditLogs />} />
        <Route path="/connectors" element={<ConnectorHealth />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/*" element={<ProtectedRoutes />} />
    </Routes>
  );
}

export function App({ queryClient = defaultQueryClient }: { queryClient?: QueryClient }) {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
