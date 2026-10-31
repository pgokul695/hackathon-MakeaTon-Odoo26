"use client";

import * as React from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { AlertCircle, AlertTriangle } from "lucide-react";
import { ApiError } from "@/lib/api-client";

interface ArchiveConfirmDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: string;
  confirmLabel?: string;
  isRestore?: boolean;
  isLoading?: boolean;
  onConfirm: () => Promise<void>;
}

export function ArchiveConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel = "Archive",
  isRestore = false,
  isLoading = false,
  onConfirm,
}: ArchiveConfirmDialogProps) {
  const [errorDetails, setErrorDetails] = React.useState<{
    code: string;
    message: string;
    referencingTemplates?: Array<{ id: string; name: string }>;
  } | null>(null);

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) {
      setErrorDetails(null);
    }
    onOpenChange(nextOpen);
  };

  const handleConfirm = async () => {
    setErrorDetails(null);
    try {
      await onConfirm();
      handleOpenChange(false);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        const details = err.details as Record<string, unknown> | null;
        setErrorDetails({
          code: err.code,
          message: err.message,
          referencingTemplates:
            (details?.active_quotation_templates as Array<{
              id: string;
              name: string;
            }>) || undefined,
        });
      } else {
        setErrorDetails({
          code: "UNKNOWN_ERROR",
          message:
            err instanceof Error
              ? err.message
              : "An unexpected error occurred.",
        });
      }
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-[480px]">
        <DialogHeader>
          <div className="flex items-center gap-3">
            <div
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${
                isRestore
                  ? "bg-[var(--success-subtle)] text-[var(--success)]"
                  : "bg-[var(--warning-subtle)] text-[var(--warning)]"
              }`}
            >
              {isRestore ? (
                <AlertCircle className="h-5 w-5" />
              ) : (
                <AlertTriangle className="h-5 w-5" />
              )}
            </div>
            <div>
              <DialogTitle className="text-base font-semibold">
                {title}
              </DialogTitle>
              <DialogDescription className="text-xs text-text-muted mt-0.5">
                {description}
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>

        {errorDetails && (
          <div className="rounded-md border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-3 text-xs text-[var(--danger)]">
            <div className="font-semibold flex items-center gap-1.5 mb-1">
              <AlertCircle className="h-4 w-4" />
              <span>
                {errorDetails.code === "REFERENCED_BY_ACTIVE_TEMPLATE"
                  ? "Cannot Archive: Referenced by Active Templates"
                  : "Action Blocked"}
              </span>
            </div>
            <p className="text-text leading-relaxed">{errorDetails.message}</p>
            {errorDetails.referencingTemplates &&
              errorDetails.referencingTemplates.length > 0 && (
                <div className="mt-2 pt-2 border-t border-[var(--danger-border)]/50">
                  <span className="font-medium text-text">Referenced by:</span>
                  <ul className="list-disc list-inside mt-1 space-y-0.5 font-medium">
                    {errorDetails.referencingTemplates.map((t) => (
                      <li key={t.id}>{t.name}</li>
                    ))}
                  </ul>
                  <p className="mt-1.5 text-[11px] text-text-muted">
                    Deactivate or remove this item from the active template(s)
                    first before archiving.
                  </p>
                </div>
              )}
          </div>
        )}

        <DialogFooter className="mt-4 gap-2 sm:gap-0">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => onOpenChange(false)}
            disabled={isLoading}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant={isRestore ? "default" : "danger"}
            size="sm"
            onClick={handleConfirm}
            disabled={isLoading}
          >
            {isLoading ? "Processing..." : confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
