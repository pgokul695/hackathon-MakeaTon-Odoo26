"use client";

import * as React from "react";
import { PricingPreviewResponse } from "@/lib/catalog-api";
import { Money } from "@/components/app/money";
import { Calculator } from "lucide-react";

interface PricingPanelProps {
  pricingPreview: PricingPreviewResponse | null;
  isLoading?: boolean;
  error?: string | null;
  className?: string;
}

export function PricingPanel({
  pricingPreview,
  isLoading = false,
  error = null,
  className = "",
}: PricingPanelProps) {
  return (
    <div className={`rounded-xl border border-border bg-surface p-5 shadow-xs space-y-4 ${className}`}>
      <div className="flex items-center justify-between pb-3 border-b border-border">
        <h3 className="text-sm font-bold text-text flex items-center gap-2">
          <Calculator className="h-4 w-4 text-primary" /> Live Pricing Preview
        </h3>
        {isLoading && (
          <span className="text-[11px] text-text-muted animate-pulse font-mono">
            Computing...
          </span>
        )}
      </div>

      {error && (
        <div className="rounded-lg border border-[var(--danger-border)] bg-[var(--danger-subtle)] p-3 text-xs text-[var(--danger)]">
          {error}
        </div>
      )}

      {!pricingPreview && !isLoading && !error && (
        <p className="text-xs text-text-muted italic text-center py-6">
          Add products and select a plan to calculate live pricing, discounts, and taxes.
        </p>
      )}

      {pricingPreview && (
        <div className="space-y-3.5 text-xs">
          {/* Product Line Breakdown */}
          {pricingPreview.lines.length > 0 && (
            <div className="space-y-2">
              <span className="text-[11px] font-semibold text-text-muted uppercase tracking-wider block">
                Product Lines
              </span>
              {pricingPreview.lines.map((ln) => (
                <div
                  key={ln.line_index}
                  className="p-2.5 rounded-lg bg-surface-raised border border-border/50 space-y-1.5"
                >
                  <div className="flex justify-between font-medium text-text">
                    <span>
                      {ln.product_name}{" "}
                      <span className="font-mono text-text-muted">x{ln.quantity}</span>
                    </span>
                    <Money amount={ln.line_gross} />
                  </div>
                  <div className="text-[11px] text-text-muted flex justify-between">
                    <span>Unit: ₹{ln.unit_price}</span>
                    <span>Net: ₹{ln.taxable_net}</span>
                  </div>
                  {ln.applied_discount_id && (
                    <div className="flex justify-between text-[11px] text-[var(--success)] font-medium">
                      <span>Discount ({ln.applied_discount_name})</span>
                      <span>-₹{ln.discount_amount}</span>
                    </div>
                  )}
                  {ln.taxes && ln.taxes.length > 0 && (
                    <div className="text-[10px] text-text-muted space-y-0.5 pt-1 border-t border-border/30">
                      {ln.taxes.map((tx) => (
                        <div key={tx.tax_id} className="flex justify-between">
                          <span>
                            {tx.tax_name} ({tx.rate_percent}%)
                          </span>
                          <span>₹{tx.amount}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Plan Recurring Fee Line */}
          {pricingPreview.plan_fee && (
            <div className="p-2.5 rounded-lg bg-muted/30 border border-border space-y-1">
              <div className="flex justify-between font-semibold text-text">
                <span>Recurring Plan Fee</span>
                <Money amount={pricingPreview.plan_fee.gross_amount} />
              </div>
              <div className="text-[11px] text-text-muted flex justify-between">
                <span>{pricingPreview.plan_fee.plan_name}</span>
                <span className="capitalize">{pricingPreview.plan_fee.billing_period}</span>
              </div>
              {pricingPreview.plan_fee.taxes && pricingPreview.plan_fee.taxes.length > 0 && (
                <div className="text-[10px] text-text-muted space-y-0.5 pt-1 border-t border-border/30">
                  {pricingPreview.plan_fee.taxes.map((tx) => (
                    <div key={tx.tax_id} className="flex justify-between">
                      <span>
                        {tx.tax_name} ({tx.rate_percent}%)
                      </span>
                      <span>₹{tx.amount}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Subscription-Level Discount (if any) */}
          {pricingPreview.order_discount_id && (
            <div className="flex justify-between text-xs font-semibold text-[var(--success)] p-2.5 rounded-lg bg-[var(--success-subtle)] border border-[var(--success-border)]">
              <span>{pricingPreview.order_discount_name}</span>
              <span>-₹{pricingPreview.order_discount_amount}</span>
            </div>
          )}

          {/* Summary Totals */}
          <div className="pt-3 border-t border-border space-y-2">
            <div className="flex justify-between text-text-muted">
              <span>Subtotal</span>
              <Money amount={pricingPreview.totals.subtotal} />
            </div>
            {parseFloat(pricingPreview.totals.discount_total) > 0 && (
              <div className="flex justify-between text-[var(--success)] font-medium">
                <span>Total Discounts</span>
                <span>-₹{pricingPreview.totals.discount_total}</span>
              </div>
            )}
            <div className="flex justify-between text-text-muted">
              <span>Taxes</span>
              <Money amount={pricingPreview.totals.tax_total} />
            </div>
            <div className="flex justify-between text-sm font-bold text-text pt-2 border-t border-border">
              <span>Grand Total</span>
              <Money amount={pricingPreview.totals.grand_total} className="text-primary text-base font-bold" />
            </div>
            <p className="text-[10px] text-text-muted italic pt-1">
              Estimate for one billing period. Discounts and taxes are computed in real time.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
