"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowRight,
  CreditCard,
  Download,
  ExternalLink,
  FileText,
  Loader2,
  Receipt,
  Search,
} from "lucide-react";
import { toast } from "sonner";

import { fetchApi } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/app/page-header";
import { EmptyState } from "@/components/app/empty-state";

interface InvoiceItem {
  id: string;
  number: string;
  customer_id: string;
  customer_name?: string;
  issue_date: string;
  due_date: string;
  status: "confirmed" | "paid" | "cancelled";
  currency: string;
  total: string;
  amount_paid: string;
  amount_due: string;
  payment_link_url?: string | null;
}

interface InvoiceListResponse {
  items: InvoiceItem[];
  next_cursor: string | null;
  has_more: boolean;
}

export default function PortalInvoicesPage() {
  const [filterStatus, setFilterStatus] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [payingInvoiceId, setPayingInvoiceId] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery<InvoiceListResponse>({
    queryKey: ["portal-invoices"],
    queryFn: () => fetchApi<InvoiceListResponse>("/api/v1/me/invoices?limit=100"),
  });

  const handlePayNow = async (invoiceId: string) => {
    try {
      setPayingInvoiceId(invoiceId);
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
      setPayingInvoiceId(null);
    }
  };

  const invoices = data?.items || [];
  const filtered = invoices.filter((inv) => {
    if (filterStatus === "unpaid" && inv.status !== "confirmed") return false;
    if (filterStatus === "paid" && inv.status !== "paid") return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return (
        inv.number?.toLowerCase().includes(q) ||
        inv.total.includes(q)
      );
    }
    return true;
  });

  const unpaidCount = invoices.filter(
    (i) => i.status === "confirmed" && parseFloat(i.amount_due) > 0
  ).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Invoices & Billing"
        description="View your confirmed invoices, download official PDF receipts, and make secure online payments via Stripe."
        badge={
          unpaidCount > 0 ? (
            <Badge variant="danger" className="font-medium text-xs">
              {unpaidCount} payment{unpaidCount > 1 ? "s" : ""} due
            </Badge>
          ) : (
            <Badge variant="outline" className="font-medium text-xs">
              All settled
            </Badge>
          )
        }
      />

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="relative w-full sm:w-64">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-text-muted" />
            <Input
              placeholder="Search by invoice #..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9 h-9 text-sm"
            />
          </div>
        </div>

        <div className="flex items-center gap-1.5 self-start sm:self-auto bg-surface-muted p-1 rounded-lg border border-border">
          <Button
            size="sm"
            variant={filterStatus === "all" ? "default" : "ghost"}
            onClick={() => setFilterStatus("all")}
            className="h-7 text-xs font-medium"
          >
            All Invoices ({invoices.length})
          </Button>
          <Button
            size="sm"
            variant={filterStatus === "unpaid" ? "default" : "ghost"}
            onClick={() => setFilterStatus("unpaid")}
            className="h-7 text-xs font-medium"
          >
            Unpaid ({unpaidCount})
          </Button>
          <Button
            size="sm"
            variant={filterStatus === "paid" ? "default" : "ghost"}
            onClick={() => setFilterStatus("paid")}
            className="h-7 text-xs font-medium"
          >
            Paid ({invoices.filter((i) => i.status === "paid").length})
          </Button>
        </div>
      </div>

      {isLoading ? (
        <Card className="border border-border">
          <CardContent className="flex items-center justify-center p-12">
            <Loader2 className="h-6 w-6 animate-spin text-primary" />
            <span className="ml-2 text-sm text-text-muted">Loading your invoices...</span>
          </CardContent>
        </Card>
      ) : error ? (
        <Card className="border border-destructive/20 bg-destructive/5">
          <CardContent className="flex items-center gap-3 p-6 text-destructive">
            <AlertCircle className="h-5 w-5" />
            <p className="text-sm font-medium">
              Failed to load invoices. Please refresh or try again later.
            </p>
          </CardContent>
        </Card>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<Receipt className="h-6 w-6 text-primary" />}
          title={search ? "No matching invoices found" : "No invoices found"}
          description={
            search
              ? "Try adjusting your search criteria."
              : "When you receive quotations and invoices for your subscriptions, they will appear here."
          }
        />
      ) : (
        <div className="grid gap-4">
          {filtered.map((inv) => {
            const isPaid = inv.status === "paid";
            const isDue = inv.status === "confirmed" && parseFloat(inv.amount_due) > 0;

            return (
              <Card
                key={inv.id}
                className="border border-border hover:border-border-strong transition-all shadow-sm"
              >
                <CardContent className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
                  <div className="flex items-start gap-4">
                    <div className="p-3 rounded-xl bg-surface-muted border border-border text-primary mt-1">
                      <FileText className="h-5 w-5" />
                    </div>
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <Link
                          href={`/portal/invoices/${inv.id}`}
                          className="font-semibold text-base text-text hover:text-primary transition-colors inline-flex items-center gap-1"
                        >
                          {inv.number}
                          <ArrowRight className="h-3.5 w-3.5 opacity-60" />
                        </Link>
                        {isPaid ? (
                          <Badge variant="outline" className="text-xs bg-success/10 text-success border-success/30">
                            Paid
                          </Badge>
                        ) : isDue ? (
                          <Badge variant="outline" className="text-xs bg-amber-500/10 text-amber-600 border-amber-500/30">
                            Payment Due
                          </Badge>
                        ) : (
                          <Badge variant="outline" className="text-xs capitalize">
                            {inv.status}
                          </Badge>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-y-1 gap-x-4 text-xs text-text-muted">
                        <span>Issued: {new Date(inv.issue_date).toLocaleDateString()}</span>
                        <span>Due: {new Date(inv.due_date).toLocaleDateString()}</span>
                        {parseFloat(inv.amount_paid) > 0 && (
                          <span className="text-success font-medium">
                            Paid: ₹{inv.amount_paid}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between md:justify-end gap-4 border-t md:border-t-0 pt-3 md:pt-0 border-border">
                    <div className="text-right">
                      <div className="text-xs text-text-muted">Total Amount</div>
                      <div className="text-base font-bold text-text">₹{inv.total}</div>
                      {isDue && (
                        <div className="text-xs font-semibold text-amber-600">
                          Balance Due: ₹{inv.amount_due}
                        </div>
                      )}
                    </div>

                    <div className="flex items-center gap-2">
                      <Button
                        asChild
                        variant="outline"
                        size="sm"
                        className="h-8 text-xs gap-1.5"
                      >
                        <a
                          href={`/api/v1/me/invoices/${inv.id}/pdf`}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          <Download className="h-3.5 w-3.5" />
                          PDF
                        </a>
                      </Button>

                      {isDue && (
                        <Button
                          size="sm"
                          className="h-8 text-xs gap-1.5 bg-primary text-primary-foreground hover:bg-primary/90 font-medium shadow-sm"
                          disabled={payingInvoiceId === inv.id}
                          onClick={() => handlePayNow(inv.id)}
                        >
                          {payingInvoiceId === inv.id ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <CreditCard className="h-3.5 w-3.5" />
                          )}
                          Pay Now
                        </Button>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
