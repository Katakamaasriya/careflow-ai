import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

interface ModuleStubPageProps {
  title: string;
  phaseLabel: string;
  description: string;
  plannedCapabilities: string[];
}

export function ModuleStubPage({
  title,
  phaseLabel,
  description,
  plannedCapabilities,
}: ModuleStubPageProps) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
            <Badge variant="teal">{phaseLabel}</Badge>
          </div>
          <p className="mt-1 text-sm text-slate-600">{description}</p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Scheduled Capabilities</CardTitle>
          <CardDescription>
            Shell route active. Full interactive controls and backend API integration follow the
            approved delivery schedule.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="list-disc pl-5 space-y-1.5 text-sm text-slate-700">
            {plannedCapabilities.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
