"use client";

import * as React from "react";
import { SubscriptionEventItem } from "@/lib/subscriptions-api";
import {
  Clock,
  User,
  Activity,
  Pause,
  Play,
  RotateCw,
  FileEdit,
  Calendar,
  MessageSquare,
  Sparkles,
} from "lucide-react";

interface EventTimelineProps {
  events: SubscriptionEventItem[];
  className?: string;
}

export function EventTimeline({ events, className = "" }: EventTimelineProps) {
  if (!events || events.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-surface p-6 text-center text-xs text-text-muted">
        No events recorded for this subscription yet.
      </div>
    );
  }

  // Sort by created_at desc (newest on top)
  const sortedEvents = [...events].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  );

  const getEventIcon = (type: string) => {
    switch (type) {
      case "created":
        return <Sparkles className="h-3.5 w-3.5 text-primary" />;
      case "status_changed":
        return <Activity className="h-3.5 w-3.5 text-[var(--accent)]" />;
      case "paused":
        return <Pause className="h-3.5 w-3.5 text-[var(--warning)]" />;
      case "resumed":
        return <Play className="h-3.5 w-3.5 text-[var(--success)]" />;
      case "lines_changed":
        return <FileEdit className="h-3.5 w-3.5 text-primary" />;
      case "validity_extended":
        return <Calendar className="h-3.5 w-3.5 text-[var(--accent)]" />;
      case "renewed":
        return <RotateCw className="h-3.5 w-3.5 text-[var(--success)]" />;
      case "note":
        return <MessageSquare className="h-3.5 w-3.5 text-text-muted" />;
      default:
        return <Clock className="h-3.5 w-3.5 text-text-muted" />;
    }
  };

  const formatEventDate = (isoStr: string) => {
    try {
      const dt = new Date(isoStr);
      return new Intl.DateTimeFormat("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      }).format(dt);
    } catch {
      return isoStr;
    }
  };

  return (
    <div className={`space-y-4 ${className}`}>
      <h3 className="text-sm font-bold text-text flex items-center gap-2">
        <Clock className="h-4 w-4 text-primary" /> Lifecycle Event Timeline
      </h3>

      <div className="relative pl-6 space-y-6 before:absolute before:left-2.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-border">
        {sortedEvents.map((ev) => {
          return (
            <div key={ev.id} className="relative group">
              {/* Dot Icon */}
              <div className="absolute -left-6 top-0.5 flex h-5 w-5 items-center justify-center rounded-full border border-border bg-surface-raised shadow-xs">
                {getEventIcon(ev.type)}
              </div>

              {/* Event Content Box */}
              <div className="rounded-lg border border-border bg-surface p-3.5 shadow-xs space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-muted text-text capitalize">
                      {ev.type.replace(/_/g, " ")}
                    </span>
                    {ev.from_status && ev.to_status && (
                      <span className="text-xs text-text-muted font-medium">
                        <span className="capitalize">{ev.from_status}</span> &rarr;{" "}
                        <span className="font-semibold text-text capitalize">{ev.to_status}</span>
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] font-mono text-text-muted">
                    {formatEventDate(ev.created_at)}
                  </span>
                </div>

                {/* Actor */}
                <div className="flex items-center gap-1.5 text-xs text-text-muted">
                  <User className="h-3 w-3" />
                  <span>
                    Actor:{" "}
                    <strong className="text-text font-medium">
                      {ev.actor_name || (ev.actor_user_id ? "Staff Member" : "System Worker")}
                    </strong>
                  </span>
                </div>

                {/* Reason */}
                {ev.reason && (
                  <div className="p-2 rounded bg-muted/40 border border-border/40 text-xs text-text">
                    <span className="font-semibold text-text-muted">Reason: </span>
                    {ev.reason}
                  </div>
                )}

                {/* Metadata details if lines changed */}
                {ev.type === "lines_changed" && ev.metadata && (
                  <div className="p-2 rounded bg-surface-raised border border-border text-[11px] text-text-muted space-y-1">
                    <span className="font-medium text-text block">Line Modification Summary:</span>
                    {Array.isArray(ev.metadata.before) && (
                      <div>
                        Before: {ev.metadata.before.length} line(s)
                      </div>
                    )}
                    {Array.isArray(ev.metadata.after) && (
                      <div>
                        After: {ev.metadata.after.length} line(s)
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
