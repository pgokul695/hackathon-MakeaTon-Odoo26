"use client";

import * as React from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export interface DateRangeFieldsProps {
  startDate: string;
  endDate: string;
  onStartDateChange: (val: string) => void;
  onEndDateChange: (val: string) => void;
  startLabel?: string;
  endLabel?: string;
  startRequired?: boolean;
  endRequired?: boolean;
  disabled?: boolean;
  error?: string | null;
}

export function DateRangeFields({
  startDate,
  endDate,
  onStartDateChange,
  onEndDateChange,
  startLabel = "Start Date",
  endLabel = "End Date",
  startRequired = false,
  endRequired = false,
  disabled = false,
  error,
}: DateRangeFieldsProps) {
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="space-y-1.5">
          <Label className="text-xs font-medium text-text">
            {startLabel}{" "}
            {startRequired && <span className="text-[var(--danger)]">*</span>}
          </Label>
          <Input
            type="date"
            value={startDate ?? ""}
            onChange={(e) => onStartDateChange(e.target.value)}
            disabled={disabled}
            className="text-xs font-mono"
          />
        </div>
        <div className="space-y-1.5">
          <Label className="text-xs font-medium text-text">
            {endLabel}{" "}
            {endRequired && <span className="text-[var(--danger)]">*</span>}
          </Label>
          <Input
            type="date"
            value={endDate ?? ""}
            min={startDate || undefined}
            onChange={(e) => onEndDateChange(e.target.value)}
            disabled={disabled}
            className="text-xs font-mono"
          />
        </div>
      </div>
      {error && (
        <p className="text-xs text-[var(--danger)] font-medium">{error}</p>
      )}
    </div>
  );
}
