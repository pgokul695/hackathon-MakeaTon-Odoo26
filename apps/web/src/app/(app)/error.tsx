"use client";

import * as React from "react";
import { AlertCircle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function AppError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  React.useEffect(() => {
    // Log client error internally
    console.error("Client boundary caught error:", error);
  }, [error]);

  return (
    <div className="flex min-h-[400px] flex-col items-center justify-center rounded-lg border border-border bg-surface p-8 text-center shadow-sm">
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-danger-subtle text-danger mb-4 border border-danger-border">
        <AlertCircle className="h-6 w-6" />
      </div>
      <h2 className="text-lg font-semibold text-text">Workspace Error</h2>
      <p className="mt-1 max-w-md text-xs text-text-muted leading-relaxed">
        {error.message ||
          "An unexpected error occurred while loading this workspace view."}
      </p>
      <div className="mt-6 flex gap-3">
        <Button onClick={() => reset()} variant="default" size="sm">
          <RefreshCw className="mr-2 h-4 w-4" />
          Retry action
        </Button>
      </div>
    </div>
  );
}
