"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { Input } from "@/components/ui/input";

export interface PercentInputProps extends Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "value" | "onChange"
> {
  value: string;
  onChange: (value: string) => void;
  max?: number;
}

export function sanitizePercentString(raw: string, maxVal = 100): string {
  if (!raw) return "";
  let cleaned = raw.replace(/[^\d.]/g, "");
  const parts = cleaned.split(".");
  if (parts.length > 2) {
    cleaned = parts[0] + "." + parts.slice(1).join("");
  }
  const match = cleaned.match(/^(\d*)(\.\d{0,2})?/);
  if (!match) return "";
  const candidate = match[0];
  const num = parseFloat(candidate);
  if (!isNaN(num) && num > maxVal) {
    return String(maxVal);
  }
  return candidate;
}

export const PercentInput = React.forwardRef<
  HTMLInputElement,
  PercentInputProps
>(
  (
    { className, value, onChange, onBlur, disabled, max = 100, ...props },
    ref,
  ) => {
    const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
      const sanitized = sanitizePercentString(e.target.value, max);
      onChange(sanitized);
    };

    const handleBlur = (e: React.FocusEvent<HTMLInputElement>) => {
      if (value && value !== ".") {
        const parts = value.split(".");
        const intPart = parts[0] || "0";
        const fracPart = (parts[1] || "").padEnd(2, "0").slice(0, 2);
        onChange(`${intPart}.${fracPart}`);
      }
      if (onBlur) {
        onBlur(e);
      }
    };

    return (
      <div className="relative flex items-center">
        <Input
          ref={ref}
          type="text"
          inputMode="decimal"
          value={value ?? ""}
          onChange={handleChange}
          onBlur={handleBlur}
          disabled={disabled}
          className={cn(
            "pr-7 font-mono tabular-nums text-sm font-medium",
            className,
          )}
          {...props}
        />
        <span
          className="absolute right-3 select-none text-xs font-semibold text-text-muted pointer-events-none"
          aria-hidden="true"
        >
          %
        </span>
      </div>
    );
  },
);

PercentInput.displayName = "PercentInput";
