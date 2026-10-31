"use client";

import React, { use, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  CreditCard,
  Download,
  ExternalLink,
  Loader2,
  Receipt,
} from "lucide-react";
import { toast } from "sonner";

import { fetchApi } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/app/page-header";

interface InvoiceLineItem {
  id: string;
  description: string;
  quantity: number;
  unit_price: string;
  tax_amount: string;
  discount_amount: string;
  subtotal: string;
  total: string;
}

interface InvoiceDetail {
  id: string;
  number: string;
  customer_id: string;
  customer_name?: string;
  subscription_id?: string | null;
  issue_date: string;
  due_date: string;
  status: "confirmed" | "paid" | "cancelled";
  currency: string;
  subtotal: string;
  tax_amount: string;
  discount_amount: string;
  total: string;
  amount_paid: string;
  amount_due: string;
  payment_link_url?: string | null;
  items: InvoiceLineItem[];
  created_at: string;
}

export default function PortalInvoiceDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const resolvedParams = use(params);
  const invoiceId = resolvedParams.id;
  const [isPaying, setIsPaying] = useState(false);

  const { data: invoice, isLoading, error } = useQuery<InvoiceDetail>({
    queryKey: ["portal-invoice", invoiceId],
    queryFn: () => fetchApi<InvoiceDetail>(`/api/v1/me/invoices/${invoiceId}`),
  });

  const handlePayNow = async () => {
    try {
      setIsPaying(true);
      const res = await fetchApi<{ payment_link_url: string }>(
        `/api/v1/me/invoices/${invoiceId}/payment-link`
      );
      if (res.payment_link_url) {
        window.location.href = res.payment_link_url;
      } else {
        toast.error("Could not generate a checkout link. Please contact support.");
      }
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Payment checkout failed");
    } finally {
      setIsPaying(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[400px] space-y-4">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
        <p className="text-sm text-text-muted">Loading invoice details...</p>
      </div>
    );
  }

  if (error || !invoice) {
    return (
      <div className="space-y-6">
        <Button asChild variant="ghost" size="sm" className="gap-2">
          <Link href="/portal/invoices">
            <ArrowLeft className="h-4 w-4" /> Back to Invoices
          </Link>
        </Button>
        <Card className="border border-destructive/20 bg-destructive/5">
          <CardContent className="flex items-center gap-3 p-6 text-destructive">
            <AlertCircle className="h-5 w-5" />
            <p className="text-sm font-medium">
              Invoice not found or you do not have permission to view it.
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  const isPaid = invoice.status === "paid";
  const isDue = invoice.status === "confirmed" && parseFloat(invoice.amount_due) > 0;

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      {/* Top action bar */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <Button asChild variant="ghost" size="sm" className="gap-1.5 text-xs text-text-muted">
          <Link href="/portal/invoices">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Invoices
          </Link>
        </Button>

        <div className="flex items-center gap-2">
          <Button asChild variant="outline" size="sm" className="h-8 text-xs gap-1.5">
            <a
              href={`/api/v1/me/invoices/${invoice.id}/pdf`}
              target="_blank"
              rel="noopener noreferrer"
            >
              <Download className="h-3.5 w-3.5" /> Download PDF
            </a>
          </Button>

          {isDue && (
            <Button
              size="sm"
              className="h-8 text-xs gap-1.5 bg-primary text-primary-foreground font-medium shadow-sm"
              disabled={isPaying}
              onClick={handlePayNow}
            >
              {isPaying ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <CreditCard className="h-3.5 w-3.5" />
              )}
              Pay Now (₹{invoice.amount_due})
            </Button>
          )}
        </div>
      </div>

      {/* Invoice Paper Document */}
      <Card className="border border-border shadow-sm overflow-hidden bg-surface">
        {/* Invoice Header */}
        <div className="p-8 border-b border-border bg-surface-muted/30">
          <div className="flex flex-col sm:flex-row justify-between items-start gap-6">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="font-bold text-xl tracking-tight text-text">
                  Bright<span className="text-primary">loop</span>
                </span>
                <Badge variant="outline" className="text-[11px] font-medium uppercase">
                  Tax Invoice
                </Badge>
              </div>
              <p className="text-xs text-text-muted">
                Brightloop Software Technologies Pvt. Ltd.<br />
                GSTIN: 29AABCB1234F1Z0<br />
                support@gokulp.online
              </p>
            </div>

            <div className="text-left sm:text-right">
              <div className="text-2xl font-bold tracking-tight text-text mb-1">
                {invoice.number}
              </div>
              <div className="flex flex-wrap sm:justify-end gap-2 items-center">
                {isPaid ? (
                  <Badge variant="outline" className="bg-success/15 text-success border-success/30 font-semibold px-2.5 py-0.5 text-xs">
                    PAID IN FULL
                  </Badge>
                ) : isDue ? (
                  <Badge variant="outline" className="bg-amber-500/15 text-amber-600 border-amber-500/30 font-semibold px-2.5 py-0.5 text-xs">
                    PAYMENT DUE
                  </Badge>
                ) : (
                  <Badge variant="outline" className="capitalize text-xs">
                    {invoice.status}
                  </Badge>
                )}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mt-8 pt-6 border-t border-border/60 text-xs">
            <div>
              <span className="text-text-muted block mb-1">Invoice Date</span>
              <span className="font-semibold text-text">
                {new Date(invoice.issue_date).toLocaleDateString()}
              </span>
            </div>
            <div>
              <span className="text-text-muted block mb-1">Payment Due</span>
              <span className="font-semibold text-text">
                {new Date(invoice.due_date).toLocaleDateString()}
              </span>
            </div>
            <div>
              <span className="text-text-muted block mb-1">Currency</span>
              <span className="font-semibold text-text">{invoice.currency} (₹)</span>
            </div>
            <div>
              <span className="text-text-muted block mb-1">Subscription</span>
              <span className="font-semibold text-text">
                {invoice.subscription_id ? (
                  <Link
                    href={`/portal/subscriptions/${invoice.subscription_id}`}
                    className="text-primary hover:underline"
                  >
                    View Plan
                  </Link>
                ) : (
                  "One-time"
                )}
              </span>
            </div>
          </div>
        </div>

        {/* Line Items Table */}
        <div className="p-8">
          <div className="rounded-lg border border-border overflow-hidden">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface-muted/60 text-text-muted border-b border-border font-medium">
                <tr>
                  <th className="py-2.5 px-4">Description</th>
                  <th className="py-2.5 px-3 text-right">Qty</th>
                  <th className="py-2.5 px-3 text-right">Unit Price</th>
                  <th className="py-2.5 px-3 text-right">Tax</th>
                  <th className="py-2.5 px-4 text-right">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {invoice.items && invoice.items.length > 0 ? (
                  invoice.items.map((item) => (
                    <tr key={item.id} className="hover:bg-surface-muted/30">
                      <td className="py-3 px-4 font-medium text-text">
                        {item.description}
                      </td>
                      <td className="py-3 px-3 text-right text-text-muted">
                        {item.quantity}
                      </td>
                      <td className="py-3 px-3 text-right text-text-muted">
                        ₹{item.unit_price}
                      </td>
                      <td className="py-3 px-3 text-right text-text-muted">
                        ₹{item.tax_amount}
                      </td>
                      <td className="py-3 px-4 text-right font-semibold text-text">
                        ₹{item.total}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={5} className="py-4 text-center text-text-muted">
                      No line items recorded.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {/* Totals Summary */}
          <div className="flex justify-end mt-6">
            <div className="w-full sm:w-72 space-y-2 text-xs">
              <div className="flex justify-between text-text-muted">
                <span>Subtotal</span>
                <span>₹{invoice.subtotal}</span>
              </div>
              {parseFloat(invoice.discount_amount) > 0 && (
                <div className="flex justify-between text-success">
                  <span>Discounts</span>
                  <span>-₹{invoice.discount_amount}</span>
                </div>
              )}
              {parseFloat(invoice.tax_amount) > 0 && (
                <div className="flex justify-between text-text-muted">
                  <span>Tax (GST)</span>
                  <span>₹{invoice.tax_amount}</span>
                </div>
              )}
              <div className="border-t border-border pt-2 flex justify-between font-bold text-sm text-text">
                <span>Total</span>
                <span>₹{invoice.total}</span>
              </div>
              <div className="flex justify-between text-text-muted pt-1">
                <span>Amount Paid</span>
                <span className="text-success font-medium">₹{invoice.amount_paid}</span>
              </div>
              <div className="border-t border-border pt-2 flex justify-between font-bold text-sm text-amber-600">
                <span>Balance Due</span>
                <span>₹{invoice.amount_due}</span>
              </div>
            </div>
          </div>
        </div>

        {/* Footer Payment Banner */}
        {isDue && (
          <div className="p-6 bg-primary/5 border-t border-primary/20 flex flex-col sm:flex-row items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-full bg-primary/10 text-primary">
                <CreditCard className="h-5 w-5" />
              </div>
              <div>
                <div className="font-semibold text-sm text-text">
                  Pay securely with Stripe
                </div>
                <div className="text-xs text-text-muted">
                  Accepts Visa, Mastercard, RuPay, and Net Banking.
                </div>
              </div>
            </div>
            <Button
              size="sm"
              className="w-full sm:w-auto bg-primary text-primary-foreground font-medium shadow-sm gap-2"
              disabled={isPaying}
              onClick={handlePayNow}
            >
              {isPaying ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <ExternalLink className="h-4 w-4" />
              )}
              Proceed to Stripe Checkout
            </Button>
          </div>
        )}
      </Card>
    </div>
  );
}
