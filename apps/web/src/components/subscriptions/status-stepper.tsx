"use client";

import * as React from "react";
import { Check, AlertTriangle, Pause, XCircle, Clock } from "lucide-react";

export type SubscriptionLifecycleStatus =
  | "draft"
  | "quotation"
  | "confirmed"
  | "active"
  | "closed";

interface StatusStepperProps {
  status: SubscriptionLifecycleStatus | string;
  isPaused?: boolean;
  quotationExpired?: boolean;
  pastExpiry?: boolean;
  closeReason?: string | null;
  className?: string;
}

const STEPS: Array<{ key: SubscriptionLifecycleStatus; label: string }> = [
  { key: "draft", label: "Draft" },
  { key: "quotation", label: "Quotation" },
  { key: "confirmed", label: "Confirmed" },
  { key: "active", label: "Active" },
  { key: "closed", label: "Closed" },
];

export function StatusStepper({
  status,
  isPaused = false,
  quotationExpired = false,
  pastExpiry = false,
  closeReason = null,
  className = "",
}: StatusStepperProps) {
  const currentStatus = (status || "draft").toLowerCase() as SubscriptionLifecycleStatus;
  const isClosed = currentStatus === "closed";

  const getStepIndex = (st: SubscriptionLifecycleStatus) => {
    switch (st) {
      case "draft":
        return 0;
      case "quotation":
        return 1;
      case "confirmed":
        return 2;
      case "active":
        return 3;
      case "closed":
        return 4;
      default:
        return 0;
    }
  };

  const currentIndex = getStepIndex(currentStatus);

  return (
    <div className={`space-y-3 ${className}`}>
      {/* Horizontal Steps Bar */}
      <div className="relative flex items-center justify-between">
        {/* Connecting Line */}
        <div className="absolute left-0 top-1/2 -translate-y-1/2 h-0.5 w-full bg-border z-0" />

        {STEPS.map((step, idx) => {
          const isCompleted = idx < currentIndex;
          const isCurrent = idx === currentIndex;
          const isUpcoming = idx > currentIndex;

          let nodeStyle = "bg-surface border-border text-text-muted";
          let icon = <span className="text-xs font-mono">{idx + 1}</span>;

          if (isCompleted) {
            nodeStyle = "bg-primary border-primary text-primary-foreground";
            icon = <Check className="h-3.5 w-3.5" />;
          } else if (isCurrent) {
            if (isClosed) {
              nodeStyle =
                closeReason === "completed"
                  ? "bg-[var(--success)] border-[var(--success)] text-[var(--success-foreground)]"
                  : "bg-[var(--danger)] border-[var(--danger)] text-white";
              icon = closeReason === "completed" ? <Check className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />;
            } else {
              nodeStyle = "bg-primary border-primary text-primary-foreground ring-4 ring-primary/20";
              icon = <span className="text-xs font-mono font-bold">{idx + 1}</span>;
            }
          }

          return (
            <div
              key={step.key}
              className="relative z-10 flex flex-col items-center group cursor-default"
            >
              <div
                className={`flex h-8 w-8 items-center justify-center rounded-full border-2 transition-all duration-200 ${nodeStyle}`}
              >
                {icon}
              </div>
              <span
                className={`mt-1.5 text-xs font-medium transition-colors ${
                  isCurrent
                    ? "text-text font-bold"
                    : isCompleted
                    ? "text-text"
                    : "text-text-muted"
                }`}
              >
                {step.label}
              </span>
            </div>
          );
        })}
      </div>

      {/* State Badges Row */}
      <div className="flex flex-wrap items-center gap-2 pt-1 justify-center sm:justify-start">
        {isPaused && (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-[var(--warning-subtle)] text-[var(--warning)] border border-[var(--warning-border)] animate-pulse">
            <Pause className="h-3 w-3" /> Active, Paused
          </span>
        )}

        {quotationExpired && currentStatus === "quotation" && (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-[var(--danger-subtle)] text-[var(--danger)] border border-[var(--danger-border)]">
            <Clock className="h-3 w-3" /> Quotation Expired
          </span>
        )}

        {pastExpiry && currentStatus === "active" && (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-[var(--warning-subtle)] text-[var(--warning)] border border-[var(--warning-border)]">
            <AlertTriangle className="h-3 w-3" /> Past Expiry (Active)
          </span>
        )}

        {isClosed && (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-muted text-text-muted border border-border">
            Closed ({closeReason ? closeReason.replace(/_/g, " ") : "Ended"})
          </span>
        )}
      </div>
    </div>
  );
}
