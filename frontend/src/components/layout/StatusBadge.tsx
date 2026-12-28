import { Badge } from "@/components/ui/badge";
import type { WorkflowState } from "@/types/careflow";

const STATE_VARIANT_MAP: Record<
  WorkflowState,
  "neutral" | "teal" | "emerald" | "amber" | "rose"
> = {
  RECEIVED: "neutral",
  VALIDATED: "teal",
  PLANNED: "teal",
  AWAITING_APPROVAL: "amber",
  EXECUTING: "teal",
  VERIFIED: "emerald",
  RESOLVED: "neutral",
  ESCALATED: "rose",
  FAILED: "rose",
};

export function WorkflowStateBadge({ state }: { state: WorkflowState }) {
  return <Badge variant={STATE_VARIANT_MAP[state]}>{state.replace("_", " ")}</Badge>;
}

export function SourceFactTag() {
  return (
    <Badge variant="emerald" className="text-[11px] uppercase tracking-wide">
      Source Fact
    </Badge>
  );
}

export function AiAdvisoryTag() {
  return (
    <Badge variant="amber" className="text-[11px] uppercase tracking-wide">
      AI Proposal (Advisory)
    </Badge>
  );
}
