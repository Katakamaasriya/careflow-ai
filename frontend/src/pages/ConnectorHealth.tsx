import { ModuleStubPage } from "@/pages/ModuleStubPage";

export function ConnectorHealth() {
  return (
    <ModuleStubPage
      title="Connector Health"
      phaseLabel="Under Development"
      description="Monitor local mock hospital connectors and trigger deterministic fault simulations for demonstration and testing."
      plannedCapabilities={[
        "Live status, latency, and simulation controls for Mock EHR, Mock Bed Management, Mock Housekeeping, and Mock Inspection",
      ]}
    />
  );
}
