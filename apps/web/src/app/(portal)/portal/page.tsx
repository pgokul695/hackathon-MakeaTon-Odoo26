"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  CreditCard,
  FileText,
  Repeat,
  AlertCircle,
  ExternalLink,
  ArrowRight,
  ShieldCheck,
  Calendar,
  CheckCircle,
} from "lucide-react";
import { toast } from "sonner";

import { fetchApi } from "@/lib/api";
import { useAuth } from "@/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface PortalSummary {
  active_subscriptions_count: number;
  outstanding_amount: string;
  overdue_count: number;
  next_invoice_date?: string | null;
  next_invoice_estimate?: string | null;
  recent_payments?: any[];
}

interface InvoiceItem {
  id: string;
  number: string | null;
  status: string;
  issue_date: string;
  due_date: string;
  grand_total: string;
  amount_paid: string;
  amount_due: string;
  currency: string;
  payment_link_url?: string | null;
  is_overdue?: boolean;
}

interface InvoicesResponse {
  items: InvoiceItem[];
}

export default function CustomerPortalOverviewPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  // Fetch portal summary
  const { data: summary, isLoading: isLoadingSummary } = useQuery<PortalSummary>({
    queryKey: ["portal", "summary"],
    queryFn: () => fetchApi<PortalSummary>("/api/v1/portal/summary"),
  });

  // Fetch customer's invoices to show outstanding
  const { data: invoicesData, isLoading: isLoadingInvoices } = useQuery<InvoicesResponse>({
    queryKey: ["me", "invoices"],
    queryFn: () => fetchApi<InvoicesResponse>("/api/v1/me/invoices"),
  });

  // Pay now link mutation
  const payNowMutation = useMutation({
    mutationFn: (invoiceId: string) =>
      fetchApi<{ payment_link_url: string }>(`/api/v1/me/invoices/${invoiceId}/payment-link`),
    onSuccess: (data) => {
      if (data.payment_link_url) {
        window.location.href = data.payment_link_url;
      } else {
        toast.error("Stripe payment link is unavailable.");
      }
    },
    onError: (err: any) => {
      toast.error(err.message || "Failed to generate checkout session");
    },
  });

  const outstandingInvoices = (invoicesData?.items || []).filter(
    (inv) => inv.status === "confirmed" && parseFloat(inv.amount_due || "0") > 0
  );

  return (
    <div className="space-y-8">
      {/* Welcome Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border pb-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text">
            Welcome, {user?.full_name || "Valued Customer"}
          </h1>
          <p className="text-xs text-text-muted mt-1">
            Manage your Brightloop software subscriptions, download tax invoices, and pay online securely.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button asChild size="sm" variant="outline" className="h-8 text-xs gap-1.5">
            <Link href="/portal/invoices">
              <FileText className="h-3.5 w-3.5" />
              All Invoices
            </Link>
          </Button>
          <Button asChild size="sm" className="h-8 text-xs gap-1.5">
            <Link href="/portal/subscriptions">
              <Repeat className="h-3.5 w-3.5" />
              Manage Subscriptions
            </Link>
          </Button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="border-border bg-surface">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-xs font-medium text-text-muted">Active Subscriptions</CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-0">
            {isLoadingSummary ? (
              <Skeleton className="h-8 w-20" />
            ) : (
              <div className="flex items-baseline justify-between">
                <div className="text-2xl font-bold text-text">
                  {summary?.active_subscriptions_count || 0}
                </div>
                <Link
                  href="/portal/subscriptions"
                  className="text-[11px] text-primary hover:underline flex items-center gap-0.5"
                >
                  View plans <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border-border bg-surface">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-xs font-medium text-text-muted">Outstanding Balance</CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-0">
            {isLoadingSummary ? (
              <Skeleton className="h-8 w-28" />
            ) : (
              <div className="flex items-baseline justify-between">
                <div className="text-2xl font-bold text-text">
                  ₹{summary?.outstanding_amount || "0.00"}
                </div>
                {summary && parseFloat(summary.outstanding_amount || "0") > 0 ? (
                  <Badge variant="outline" className="bg-amber-500/10 text-amber-600 border-amber-500/20 text-[10px]">
                    Payment Pending
                  </Badge>
                ) : (
                  <Badge variant="outline" className="bg-emerald-500/10 text-emerald-600 border-emerald-500/20 text-[10px]">
                    All Paid Up
                  </Badge>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border-border bg-surface">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-xs font-medium text-text-muted">Next Renewal Estimate</CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-0">
            {isLoadingSummary ? (
              <Skeleton className="h-8 w-24" />
            ) : (
              <div className="space-y-0.5">
                <div className="text-2xl font-bold text-text">
                  {summary?.next_invoice_estimate ? `₹${summary.next_invoice_estimate}` : "—"}
                </div>
                {summary?.next_invoice_date && (
                  <div className="text-[11px] text-text-muted">
                    Due on {summary.next_invoice_date}
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Outstanding Invoices with Pay Now */}
      <Card className="border-border bg-surface">
        <CardHeader className="p-5 border-b border-border flex flex-row items-center justify-between">
          <div className="space-y-1">
            <CardTitle className="text-sm font-semibold text-text">Pending Invoices</CardTitle>
            <p className="text-xs text-text-muted">Invoices requiring payment.</p>
          </div>
          {outstandingInvoices.length > 0 && (
            <Badge variant="outline" className="bg-amber-500/10 text-amber-600 border-amber-500/20 text-xs">
              {outstandingInvoices.length} outstanding
            </Badge>
          )}
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow className="border-border">
                <TableHead className="text-xs font-semibold">Invoice #</TableHead>
                <TableHead className="text-xs font-semibold">Due Date</TableHead>
                <TableHead className="text-xs font-semibold text-right">Amount Due</TableHead>
                <TableHead className="text-xs font-semibold">Status</TableHead>
                <TableHead className="w-32 text-right"></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoadingInvoices ? (
                Array.from({ length: 3 }).map((_, i) => (
                  <TableRow key={i} className="border-border">
                    <TableCell><Skeleton className="h-4 w-28" /></TableCell>
                    <TableCell><Skeleton className="h-4 w-20" /></TableCell>
                    <TableCell><Skeleton className="h-4 w-16 ml-auto" /></TableCell>
                    <TableCell><Skeleton className="h-5 w-16" /></TableCell>
                    <TableCell><Skeleton className="h-8 w-24 ml-auto" /></TableCell>
                  </TableRow>
                ))
              ) : outstandingInvoices.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5} className="h-28 text-center text-xs text-text-muted">
                    <CheckCircle className="h-6 w-6 text-emerald-500 mx-auto mb-2" />
                    You have no outstanding invoices. All subscriptions are in good standing!
                  </TableCell>
                </TableRow>
              ) : (
                outstandingInvoices.map((inv) => (
                  <TableRow key={inv.id} className="border-border text-xs hover:bg-surface-elevated/40">
                    <TableCell className="font-mono font-medium text-text">
                      <Link href={`/portal/invoices/${inv.id}`} className="hover:text-primary hover:underline">
                        {inv.number}
                      </Link>
                    </TableCell>
                    <TableCell className="text-text-muted">{inv.due_date}</TableCell>
                    <TableCell className="text-right font-bold text-text">
                      ₹{inv.amount_due}
                    </TableCell>
                    <TableCell>
                      {inv.is_overdue ? (
                        <Badge variant="outline" className="bg-amber-500/10 text-amber-600 border-amber-500/20 text-[10px]">
                          Overdue
                        </Badge>
                      ) : (
                        <Badge variant="outline" className="bg-primary/10 text-primary border-primary/20 text-[10px]">
                          Confirmed
                        </Badge>
                      )}
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        size="sm"
                        className="h-8 text-xs gap-1.5"
                        onClick={() => payNowMutation.mutate(inv.id)}
                        disabled={payNowMutation.isPending}
                      >
                        <CreditCard className="h-3 w-3" />
                        Pay Now
                      </Button>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
