import * as React from "react";
import { cn } from "@/lib/utils";

interface DataTableShellProps {
  toolbar?: React.ReactNode;
  children: React.ReactNode;
  pagination?: React.ReactNode;
  totalItems?: number;
  className?: string;
}

export function DataTableShell({
  toolbar,
  children,
  pagination,
  totalItems,
  className,
}: DataTableShellProps) {
  return (
    <div className={cn("space-y-4", className)}>
      {toolbar && (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          {toolbar}
        </div>
      )}

      <div className="rounded-lg border border-border bg-surface shadow-sm overflow-hidden">
        {children}
      </div>

      {(pagination || totalItems !== undefined) && (
        <div className="flex flex-col items-center justify-between gap-3 px-1 sm:flex-row text-xs text-text-muted">
          {totalItems !== undefined && (
            <div>
              Total{" "}
              <span className="font-medium text-text tabular-nums">
                {totalItems}
              </span>{" "}
              records
            </div>
          )}
          {pagination && <div className="ml-auto">{pagination}</div>}
        </div>
      )}
    </div>
  );
}
