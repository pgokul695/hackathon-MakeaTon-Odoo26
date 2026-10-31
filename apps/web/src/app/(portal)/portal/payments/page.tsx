"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Clock,
  CreditCard,
  FileText,
  Loader2,
  Receipt,
  Search,
  XCircle,
} from "lucide-react";

import { fetchApi } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/app/page-header";
import { EmptyState } from "@/components/app/empty-state";

interface PaymentItem {
  id: string;
  invoice_id: string;
  customer_id: string;
  amount: string;
  currency: string;
  method: string;
  reference?: string | null;
  status: "pending" | "confirmed" | "failed" | "refunded";
  notes?: string | null;
  created_at: string;
}

interface PaymentListResponse {
  items: PaymentItem[];
  next_cursor: string | null;
  has_more: boolean;
}

export default function PortalPaymentsPage() {
  const [search, setSearch] = useState("");

  const { data, isLoading, error } = useQuery<PaymentListResponse>({
    queryKey: ["portal-payments"],
    queryFn: () => fetchApi<PaymentListResponse>("/api/v1/me/payments?limit=100"),
  });

  const payments = data?.items || [];
  const filtered = payments.filter((p) => {
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    return (
      p.id.toLowerCase().includes(q) ||
      p.method.toLowerCase().includes(q) ||
      (p.reference && p.reference.toLowerCase().includes(q)) ||
      p.amount.includes(q)
    );
  });

  const totalPaid = payments
    .filter((p) => p.status === "confirmed")
    .reduce((sum, p) => sum + parseFloat(p.amount || "0"), 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Payment Receipts & History"
        description="Review all recorded transactions, card charges via Stripe, and payment receipts."
        badge={
          <Badge variant="outline" className="font-medium text-xs">
            {payments.length} transaction{payments.length === 1 ? "" : "s"}
          </Badge>
        }
      />

      {/* Summary KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="border border-border">
          <CardContent className="p-4">
            <div className="text-xs text-text-muted font-medium">Total Paid to Date</div>
            <div className="text-2xl font-bold text-text mt-1">₹{totalPaid.toFixed(2)}</div>
          </CardContent>
        </Card>
        <Card className="border border-border">
          <CardContent className="p-4">
            <div className="text-xs text-text-muted font-medium">Successful Payments</div>
            <div className="text-2xl font-bold text-success mt-1">
              {payments.filter((p) => p.status === "confirmed").length}
            </div>
          </CardContent>
        </Card>
        <Card className="border border-border">
          <CardContent className="p-4">
            <div className="text-xs text-text-muted font-medium">Default Payment Currency</div>
            <div className="text-2xl font-bold text-text mt-1">INR (₹)</div>
          </CardContent>
        </Card>
      </div>

      {/* Search Input */}
      <div className="flex items-center gap-2">
        <div className="relative w-full sm:w-72">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-text-muted" />
          <Input
            placeholder="Search payments by reference..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9 h-9 text-sm"
          />
        </div>
      </div>

      {isLoading ? (
        <Card className="border border-border">
          <CardContent className="flex items-center justify-center p-12">
            <Loader2 className="h-6 w-6 animate-spin text-primary" />
            <span className="ml-2 text-sm text-text-muted">Loading payments history...</span>
          </CardContent>
        </Card>
      ) : error ? (
        <Card className="border border-destructive/20 bg-destructive/5">
          <CardContent className="flex items-center gap-3 p-6 text-destructive">
            <AlertCircle className="h-5 w-5" />
            <p className="text-sm font-medium">
              Failed to load payments history. Please try again later.
            </p>
          </CardContent>
        </Card>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<Receipt className="h-6 w-6 text-primary" />}
          title={search ? "No matching payments found" : "No payment history"}
          description={
            search
              ? "Try adjusting your search criteria."
              : "When payments are made against your invoices, your transaction records will appear here."
          }
        />
      ) : (
        <div className="border border-border rounded-xl overflow-hidden bg-surface shadow-sm">
          <table className="w-full text-left text-xs">
            <thead className="bg-surface-muted border-b border-border text-text-muted font-medium">
              <tr>
                <th className="py-3 px-4">Transaction / ID</th>
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4">Payment Method</th>
                <th className="py-3 px-4">Invoice</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {filtered.map((item) => {
                const isConfirmed = item.status === "confirmed";
                const isFailed = item.status === "failed";
                const isPending = item.status === "pending";

                return (
                  <tr key={item.id} className="hover:bg-surface-muted/40 transition-colors">
                    <td className="py-3.5 px-4 font-mono text-xs text-text">
                      <div className="font-semibold">
                        {item.reference || item.id.slice(0, 12)}
                      </div>
                      {item.reference && (
                        <div className="text-[10px] text-text-muted">{item.id.slice(0, 8)}...</div>
                      )}
                    </td>
                    <td className="py-3.5 px-4 text-text-muted">
                      {new Date(item.created_at).toLocaleDateString()}
                    </td>
                    <td className="py-3.5 px-4">
                      <span className="inline-flex items-center gap-1.5 capitalize font-medium text-text">
                        <CreditCard className="h-3.5 w-3.5 text-text-muted" />
                        {item.method.replace("_", " ")}
                      </span>
                    </td>
                    <td className="py-3.5 px-4">
                      <Link
                        href={`/portal/invoices/${item.invoice_id}`}
                        className="text-primary hover:underline inline-flex items-center gap-1 font-medium"
                      >
                        <FileText className="h-3 w-3" /> View Invoice
                      </Link>
                    </td>
                    <td className="py-3.5 px-4">
                      {isConfirmed ? (
                        <Badge variant="outline" className="bg-success/10 text-success border-success/30 text-[11px] gap-1">
                          <CheckCircle2 className="h-3 w-3" /> Confirmed
                        </Badge>
                      ) : isFailed ? (
                        <Badge variant="outline" className="bg-destructive/10 text-destructive border-destructive/30 text-[11px] gap-1">
                          <XCircle className="h-3 w-3" /> Failed
                        </Badge>
                      ) : (
                        <Badge variant="outline" className="bg-amber-500/10 text-amber-600 border-amber-500/30 text-[11px] gap-1">
                          <Clock className="h-3 w-3" /> Pending
                        </Badge>
                      )}
                    </td>
                    <td className="py-3.5 px-4 text-right font-bold text-sm text-text">
                      ₹{item.amount}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
