import * as React from "react";
import { cn } from "@/lib/utils";

const DEFAULT_CURRENCY = "INR";
const DEFAULT_LOCALE = "en-IN";

interface MoneyProps {
  amount: number | string | null | undefined;
  currency?: string;
  locale?: string;
  minimumFractionDigits?: number;
  maximumFractionDigits?: number;
  showSign?: boolean;
  className?: string;
}

export function Money({
  amount,
  currency = DEFAULT_CURRENCY,
  locale = DEFAULT_LOCALE,
  minimumFractionDigits = 2,
  maximumFractionDigits = 2,
  showSign = false,
  className,
}: MoneyProps) {
  const numericAmount =
    typeof amount === "string" ? parseFloat(amount) : Number(amount ?? 0);

  const formatted = React.useMemo(() => {
    if (isNaN(numericAmount)) {
      return "—";
    }

    try {
      const formatter = new Intl.NumberFormat(locale, {
        style: "currency",
        currency: currency,
        minimumFractionDigits,
        maximumFractionDigits,
        signDisplay: showSign ? "always" : "auto",
      });
      return formatter.format(numericAmount);
    } catch {
      // Fallback if locale or currency is unrecognized
      return `${currency} ${numericAmount.toFixed(minimumFractionDigits)}`;
    }
  }, [
    numericAmount,
    currency,
    locale,
    minimumFractionDigits,
    maximumFractionDigits,
    showSign,
  ]);

  return (
    <span
      className={cn(
        "tabular-nums font-mono font-medium tracking-tight",
        className,
      )}
    >
      {formatted}
    </span>
  );
}
