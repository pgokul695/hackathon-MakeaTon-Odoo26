import * as React from "react";
import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: React.ReactNode;
  delta?: {
    value: number | string;
    trend: "up" | "down" | "neutral";
    period?: string;
  };
  sparkline?: React.ReactNode;
  icon?: React.ReactNode;
  className?: string;
}

export function StatCard({
  label,
  value,
  delta,
  sparkline,
  icon,
  className,
}: StatCardProps) {
  return (
    <Card className={cn("overflow-hidden", className)}>
      <CardContent className="p-5">
        <div className="flex items-center justify-between">
          <p className="text-xs font-medium uppercase tracking-wider text-text-muted">
            {label}
          </p>
          {icon && (
            <div className="text-text-muted p-1.5 rounded-md bg-surface-raised border border-border">
              {icon}
            </div>
          )}
        </div>

        <div className="mt-3 flex items-baseline justify-between gap-2">
          <div className="text-2xl font-bold tracking-tight text-text tabular-nums">
            {value}
          </div>
          {sparkline && <div className="shrink-0">{sparkline}</div>}
        </div>

        {delta && (
          <div className="mt-3 flex items-center gap-1.5 text-xs">
            <span
              className={cn(
                "inline-flex items-center gap-0.5 font-medium tabular-nums px-1.5 py-0.5 rounded",
                delta.trend === "up" &&
                  "text-success bg-success-subtle border border-success-border",
                delta.trend === "down" &&
                  "text-danger bg-danger-subtle border border-danger-border",
                delta.trend === "neutral" &&
                  "text-text-muted bg-surface-raised border border-border",
              )}
            >
              {delta.trend === "up" && <ArrowUpRight className="h-3 w-3" />}
              {delta.trend === "down" && <ArrowDownRight className="h-3 w-3" />}
              {delta.trend === "neutral" && <Minus className="h-3 w-3" />}
              {delta.value}
            </span>
            <span className="text-text-muted text-[11px]">
              {delta.period || "vs last month"}
            </span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
