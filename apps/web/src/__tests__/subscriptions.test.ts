import { describe, it, expect } from "vitest";
import { ActionCapability } from "@/lib/subscriptions-api";

// Pure helper function for date defaulting
export function computeDefaultExpiryDate(startDateStr: string): string {
  if (!startDateStr) return "";
  const d = new Date(startDateStr);
  if (isNaN(d.getTime())) return "";
  d.setFullYear(d.getFullYear() + 1);
  return d.toISOString().split("T")[0];
}

// Pure helper function for allowed action capability presentation
export function resolveActionCapability(
  allowedActions: ActionCapability[],
  actionKey: string
): { allowed: boolean; disabledReason: string | null } {
  const cap = allowedActions.find((a) => a.action === actionKey);
  if (!cap) {
    return {
      allowed: false,
      disabledReason: "Action is not available in the current subscription state.",
    };
  }
  return {
    allowed: cap.allowed,
    disabledReason: cap.allowed
      ? null
      : cap.disabled_reason || "Action is currently disabled.",
  };
}

describe("Subscription Date Defaulting Logic", () => {
  it("defaults expiry date to exactly 1 year after start date", () => {
    expect(computeDefaultExpiryDate("2026-10-31")).toBe("2027-10-31");
    expect(computeDefaultExpiryDate("2026-01-01")).toBe("2027-01-01");
    expect(computeDefaultExpiryDate("2026-06-15")).toBe("2027-06-15");
  });

  it("handles leap years gracefully", () => {
    // 2024 is a leap year; 2024-02-29 + 1 year
    const nextYear = computeDefaultExpiryDate("2024-02-29");
    expect(nextYear).toBe("2025-03-01");
  });

  it("handles empty or invalid date strings", () => {
    expect(computeDefaultExpiryDate("")).toBe("");
    expect(computeDefaultExpiryDate("not-a-date")).toBe("");
  });
});

describe("Subscription Allowed Actions & Disabled Reason Presentation", () => {
  const mockCapabilities: ActionCapability[] = [
    {
      action: "send_quotation",
      allowed: false,
      disabled_reason: "Quotation already sent (current status: active).",
    },
    {
      action: "confirm",
      allowed: false,
      disabled_reason: "Subscription is not in quotation status.",
    },
    {
      action: "pause",
      allowed: true,
      disabled_reason: null,
    },
    {
      action: "resume",
      allowed: false,
      disabled_reason: "Subscription is not paused.",
    },
    {
      action: "renew",
      allowed: false,
      disabled_reason: "Plan 'Basic Starter' does not allow renewals (renewable=False).",
    },
    {
      action: "close",
      allowed: false,
      disabled_reason: "Plan 'Enterprise Custom' does not allow manual closing (closable=False).",
    },
  ];

  it("correctly identifies allowed actions with null disabled reason", () => {
    const pauseCap = resolveActionCapability(mockCapabilities, "pause");
    expect(pauseCap.allowed).toBe(true);
    expect(pauseCap.disabledReason).toBeNull();
  });

  it("correctly extracts disabled reasons for state machine gated actions", () => {
    const quoteCap = resolveActionCapability(mockCapabilities, "send_quotation");
    expect(quoteCap.allowed).toBe(false);
    expect(quoteCap.disabledReason).toBe(
      "Quotation already sent (current status: active)."
    );

    const resumeCap = resolveActionCapability(mockCapabilities, "resume");
    expect(resumeCap.allowed).toBe(false);
    expect(resumeCap.disabledReason).toBe("Subscription is not paused.");
  });

  it("correctly displays plan-flag gating disabled reasons (renewable, closable)", () => {
    const renewCap = resolveActionCapability(mockCapabilities, "renew");
    expect(renewCap.allowed).toBe(false);
    expect(renewCap.disabledReason).toContain("does not allow renewals");

    const closeCap = resolveActionCapability(mockCapabilities, "close");
    expect(closeCap.allowed).toBe(false);
    expect(closeCap.disabledReason).toContain("does not allow manual closing");
  });

  it("returns fallback disabled reason when action is absent from capabilities list", () => {
    const unknownCap = resolveActionCapability(mockCapabilities, "unknown_action");
    expect(unknownCap.allowed).toBe(false);
    expect(unknownCap.disabledReason).toBe(
      "Action is not available in the current subscription state."
    );
  });
});
