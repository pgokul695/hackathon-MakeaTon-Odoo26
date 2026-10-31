"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";

export type StateBadgeType =
  "active" | "available" | "scheduled" | "expired" | "exhausted" | "archived";

interface StateBadgeProps {
  state: StateBadgeType | string;
  className?: string;
}

export function StateBadge({ state, className }: StateBadgeProps) {
  const normalized = (state || "").toLowerCase() as StateBadgeType;

  switch (normalized) {
    case "active":
    case "available":
      return (
        <Badge
          variant="outline"
          className={cn(
            "bg-[var(--success-subtle)] text-[var(--success)] border-[var(--success-border)] font-medium text-[11px] px-2 py-0.5 capitalize",
            className,
          )}
        >
          <span className="w-1.5 h-1.5 rounded-full bg-[var(--success)] mr-1.5 inline-block" />
          {normalized === "available" ? "Available" : "Active"}
        </Badge>
      );

    case "scheduled":
      return (
        <Badge
          variant="outline"
          className={cn(
            "bg-[var(--info-subtle)] text-[var(--info)] border-[var(--info-border)] font-medium text-[11px] px-2 py-0.5 capitalize",
            className,
          )}
        >
          <span className="w-1.5 h-1.5 rounded-full bg-[var(--info)] mr-1.5 inline-block" />
          Scheduled
        </Badge>
      );

    case "exhausted":
      return (
        <Badge
          variant="outline"
          className={cn(
            "bg-[var(--warning-subtle)] text-[var(--warning)] border-[var(--warning-border)] font-medium text-[11px] px-2 py-0.5 capitalize",
            className,
          )}
        >
          <span className="w-1.5 h-1.5 rounded-full bg-[var(--warning)] mr-1.5 inline-block" />
          Exhausted
        </Badge>
      );

    case "expired":
      return (
        <Badge
          variant="outline"
          className={cn(
            "bg-[var(--muted)] text-[var(--text-muted)] border-[var(--border)] font-medium text-[11px] px-2 py-0.5 capitalize",
            className,
          )}
        >
          <span className="w-1.5 h-1.5 rounded-full bg-[var(--text-muted)] mr-1.5 inline-block" />
          Expired
        </Badge>
      );

    case "archived":
      return (
        <Badge
          variant="outline"
          className={cn(
            "bg-[var(--danger-subtle)] text-[var(--danger)] border-[var(--danger-border)] font-medium text-[11px] px-2 py-0.5 capitalize",
            className,
          )}
        >
          <span className="w-1.5 h-1.5 rounded-full bg-[var(--danger)] mr-1.5 inline-block" />
          Archived
        </Badge>
      );

    default:
      return (
        <Badge
          variant="outline"
          className={cn("text-[11px] px-2 py-0.5 capitalize", className)}
        >
          {state}
        </Badge>
      );
  }
}
