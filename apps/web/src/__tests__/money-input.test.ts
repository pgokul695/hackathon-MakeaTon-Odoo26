import { describe, it, expect } from "vitest";
import {
  sanitizeMoneyString,
  isValidMoneyString,
  formatMoneyOnBlur,
} from "@/components/catalog/money-input";
import { sanitizePercentString } from "@/components/catalog/percent-input";

describe("MoneyInput Parsing and Sanitization", () => {
  it("sanitizes valid integer and decimal strings accurately without floating-point artifacts", () => {
    expect(sanitizeMoneyString("1000")).toBe("1000");
    expect(sanitizeMoneyString("560.50")).toBe("560.50");
    expect(sanitizeMoneyString("0.00")).toBe("0.00");
    expect(sanitizeMoneyString("0")).toBe("0");
  });

  it("truncates fractions to at most 2 decimal places without rounding float errors", () => {
    // 0.1 + 0.2 in JavaScript floats produces 0.30000000000000004
    // String-based handling must never produce float artifacts
    const inputWithExtraDecimals = "0.30000000000000004";
    const sanitized = sanitizeMoneyString(inputWithExtraDecimals);
    expect(sanitized).toBe("0.30");
    expect(sanitized).not.toContain("0000000000000004");
  });

  it("strips non-numeric characters and extra decimal points safely", () => {
    expect(sanitizeMoneyString("$1,234.56")).toBe("1234.56");
    expect(sanitizeMoneyString("abc500.25xyz")).toBe("500.25");
    expect(sanitizeMoneyString("10.20.30")).toBe("10.20");
    expect(sanitizeMoneyString("-50.00")).toBe("50.00"); // non-negative enforced
  });

  it("formats input to exact 2-decimal money strings on blur", () => {
    expect(formatMoneyOnBlur("1000")).toBe("1000.00");
    expect(formatMoneyOnBlur("50.5")).toBe("50.50");
    expect(formatMoneyOnBlur("0")).toBe("0.00");
    expect(formatMoneyOnBlur(".")).toBe("0.00");
    expect(formatMoneyOnBlur("")).toBe("0.00");
    expect(formatMoneyOnBlur("560.00")).toBe("560.00");
  });

  it("validates money strings with isValidMoneyString", () => {
    expect(isValidMoneyString("560.00")).toBe(true);
    expect(isValidMoneyString("1000.5")).toBe(true);
    expect(isValidMoneyString("0")).toBe(true);
    expect(isValidMoneyString("")).toBe(false);
    expect(isValidMoneyString("abc")).toBe(false);
    expect(isValidMoneyString("10.123")).toBe(false);
    expect(isValidMoneyString("-10.00")).toBe(false);
  });
});

describe("PercentInput Sanitization", () => {
  it("caps values at 100% and restricts to 2 decimals", () => {
    expect(sanitizePercentString("18.00")).toBe("18.00");
    expect(sanitizePercentString("5.5")).toBe("5.5");
    expect(sanitizePercentString("150")).toBe("100");
    expect(sanitizePercentString("99.999")).toBe("99.99");
  });
});
