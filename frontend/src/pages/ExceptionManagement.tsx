import { ModuleStubPage } from "@/pages/ModuleStubPage";

export function ExceptionManagement() {
  return (
    <ModuleStubPage
      title="Exception Management"
      phaseLabel="Under Development"
      description="Staff escalation queue for policy blocks, missing confirmations, connector faults, and verification mismatches."
      plannedCapabilities={[
        "All 8 exception categories: missing vacancy, invalid events, restrictions, resource unavailability, missing inspection, failed writes, verification mismatch, duplicate events",
        "Staff escalation triage and safe manual reconciliation actions",
      ]}
    />
  );
}
