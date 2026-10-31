import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export type SubscriptionState =
  "draft" | "quotation" | "confirmed" | "active" | "paused" | "closed";

export type InvoiceState =
  "draft" | "confirmed" | "paid" | "cancelled" | "overdue";

type StatusBadgeProps =
  | {
      type: "subscription";
      status: SubscriptionState;
      className?: string;
    }
  | {
      type: "invoice";
      status: InvoiceState;
      className?: string;
    };

const statusConfig: Record<
  string,
  {
    label: string;
    variant:
      "default" | "secondary" | "success" | "warning" | "danger" | "info";
    dotColor: string;
  }
> = {
  // Subscription states
  "subscription:draft": {
    label: "Draft",
    variant: "secondary",
    dotColor: "bg-text-muted",
  },
  "subscription:quotation": {
    label: "Quotation",
    variant: "info",
    dotColor: "bg-info",
  },
  "subscription:confirmed": {
    label: "Confirmed",
    variant: "default",
    dotColor: "bg-primary",
  },
  "subscription:active": {
    label: "Active",
    variant: "success",
    dotColor: "bg-success",
  },
  "subscription:paused": {
    label: "Paused",
    variant: "warning",
    dotColor: "bg-warning",
  },
  "subscription:closed": {
    label: "Closed",
    variant: "danger",
    dotColor: "bg-danger",
  },

  // Invoice states
  "invoice:draft": {
    label: "Draft",
    variant: "secondary",
    dotColor: "bg-text-muted",
  },
  "invoice:confirmed": {
    label: "Confirmed",
    variant: "info",
    dotColor: "bg-info",
  },
  "invoice:paid": { label: "Paid", variant: "success", dotColor: "bg-success" },
  "invoice:cancelled": {
    label: "Cancelled",
    variant: "secondary",
    dotColor: "bg-text-muted",
  },
  "invoice:overdue": {
    label: "Overdue",
    variant: "danger",
    dotColor: "bg-danger",
  },
};

export function StatusBadge({ type, status, className }: StatusBadgeProps) {
  const key = `${type}:${status}`;
  const config = statusConfig[key] || {
    label: status,
    variant: "secondary" as const,
    dotColor: "bg-text-muted",
  };

  return (
    <Badge
      variant={config.variant}
      className={cn(
        "gap-1.5 font-medium tracking-normal text-[11px] capitalize py-0.5",
        className,
      )}
    >
      <span
        className={cn("h-1.5 w-1.5 rounded-full shrink-0", config.dotColor)}
      />
      {config.label}
    </Badge>
  );
}
