"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { getLiveness } from "@/lib/api";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

export function ApiStatusBadge({ className }: { className?: string }) {
  const { data, isError, isLoading } = useQuery({
    queryKey: ["api-health"],
    queryFn: getLiveness,
    refetchInterval: 10000, // check every 10 seconds
    retry: 1,
  });

  const isConnected = !isError && data?.status === "ok";

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <div
            id="api-connection-status"
            className={cn(
              "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border cursor-default select-none transition-colors",
              isConnected
                ? "bg-success-subtle text-success border-success-border"
                : "bg-danger-subtle text-danger border-danger-border",
              className,
            )}
          >
            <span
              className={cn(
                "h-2 w-2 rounded-full",
                isConnected ? "bg-success animate-pulse" : "bg-danger",
              )}
            />
            <span className="hidden sm:inline">
              {isLoading
                ? "Checking..."
                : isConnected
                  ? "API Connected"
                  : "API Unreachable"}
            </span>
          </div>
        </TooltipTrigger>
        <TooltipContent>
          <div className="space-y-1 text-xs">
            <p className="font-semibold">
              {isConnected
                ? "FastAPI Backend Online"
                : "FastAPI Backend Unreachable"}
            </p>
            <p className="text-text-muted">
              {isConnected
                ? `Environment: ${data?.environment || "development"}`
                : "Unable to reach http://localhost:8000"}
            </p>
          </div>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}
