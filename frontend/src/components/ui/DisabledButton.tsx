import { Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface DisabledButtonProps {
  children: React.ReactNode;
  requiredPermission: string;
  requiredRole: string;
  className?: string;
  size?: "sm" | "md";
  variant?: "primary" | "secondary" | "ghost";
}

export function DisabledButton({
  children,
  requiredPermission,
  requiredRole,
  className,
  size = "md",
  variant = "secondary",
}: DisabledButtonProps) {
  return (
    <div className="relative inline-block group">
      <Button
        disabled
        size={size}
        variant={variant}
        className={cn("opacity-50 cursor-not-allowed", className)}
      >
        <Lock className="h-3 w-3 mr-1" />
        {children}
      </Button>
      <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 hidden group-hover:block z-50">
        <div className="bg-slate-900 text-white text-xs rounded-lg px-3 py-2 whitespace-nowrap shadow-lg">
          <p className="font-medium mb-1">Action Not Authorized</p>
          <p className="text-slate-300">
            Requires: {requiredRole}
          </p>
          <p className="text-slate-400 text-[10px] mt-1">
            {requiredPermission}
          </p>
        </div>
      </div>
    </div>
  );
}
