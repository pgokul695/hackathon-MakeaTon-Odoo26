"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { Input } from "@/components/ui/input";

export interface MoneyInputProps extends Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "value" | "onChange"
> {
  value: string;
  onChange: (value: string) => void;
  currencyPrefix?: string;
}

/**
 * Sanitizes a raw input string to ensure it adheres to a valid decimal currency string:
 * Non-negative, digits only, at most one decimal point, and at most 2 fractional digits.
 */
export function sanitizeMoneyString(raw: string): string {
  if (!raw) return "";
  // Strip anything that is not a digit or dot
  let cleaned = raw.replace(/[^\d.]/g, "");
  // Keep only the first dot
  const parts = cleaned.split(".");
  if (parts.length > 2) {
    cleaned = parts[0] + "." + parts.slice(1).join("");
  }
  // Max 2 decimal places
  const match = cleaned.match(/^(\d*)(\.\d{0,2})?/);
  return match ? match[0] : "";
}

/**
 * Checks if a string is a valid positive/zero 2-decimal money format (e.g. "560.00" or "0.00").
 */
export function isValidMoneyString(val: string): boolean {
  if (!val) return false;
  return /^\d+(\.\d{1,2})?$/.test(val);
}

/**
 * Formats a money string to exactly 2 decimal places on blur without float conversion.
 */
export function formatMoneyOnBlur(val: string): string {
  if (!val || val === ".") return "0.00";
  const parts = val.split(".");
  const intPart = parts[0] || "0";
  const fracPart = (parts[1] || "").padEnd(2, "0").slice(0, 2);
  return `${intPart}.${fracPart}`;
}

export const MoneyInput = React.forwardRef<HTMLInputElement, MoneyInputProps>(
  (
    {
      className,
      value,
      onChange,
      currencyPrefix = "₹",
      onBlur,
      disabled,
      ...props
    },
    ref,
  ) => {
    const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
      const sanitized = sanitizeMoneyString(e.target.value);
      onChange(sanitized);
    };

    const handleBlur = (e: React.FocusEvent<HTMLInputElement>) => {
      if (value) {
        const formatted = formatMoneyOnBlur(value);
        onChange(formatted);
      }
      if (onBlur) {
        onBlur(e);
      }
    };

    return (
      <div className="relative flex items-center">
        {currencyPrefix && (
          <span
            className="absolute left-3 select-none text-xs font-semibold text-text-muted pointer-events-none"
            aria-hidden="true"
          >
            {currencyPrefix}
          </span>
        )}
        <Input
          ref={ref}
          type="text"
          inputMode="decimal"
          value={value ?? ""}
          onChange={handleChange}
          onBlur={handleBlur}
          disabled={disabled}
          className={cn(
            currencyPrefix ? "pl-7" : "",
            "font-mono tabular-nums text-sm font-medium",
            className,
          )}
          {...props}
        />
      </div>
    );
  },
);

MoneyInput.displayName = "MoneyInput";
